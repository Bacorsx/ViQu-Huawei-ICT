"""Modelo de borde (rama ViQu-Huawei): pronóstico de nivel que corre EN EL GATEWAY, sin la central ni Internet.

Por qué: si la central queda sin enlace, el gateway sigue dando el semáforo (capa crítica), pero hoy pierde el
pronóstico. Con este modelo el gateway también pronostica, y la vigilancia de silencio puede cruzar «el modelo decía
rojo» con «el sensor calló» (reunión Ledezma, P7). Es además la pieza de IA en el borde con Ascend que pide la línea
Innovation de Huawei ICT Competition (Investigacion/08_Huawei).

Qué es: un perceptrón multicapa (config.HUAWEI["capas_ocultas"]) con una salida por horizonte (Δnivel en cm), con las
variables que el gateway puede calcular solo con las tramas (FEATURES_BORDE: sin humedad ni hora). El modelo XGBoost +
SHAP de la central sigue siendo el de referencia; este se compara con él en la misma validación por eventos.

Motores de entrenamiento (mismo formato de salida):
  - MindSpore (si está instalado: Orange Pi AIpro, ModelArts o un entorno Python 3.9–3.11) → borde.npz + borde.mindir;
  - scikit-learn (siempre disponible) → borde.npz.
borde.mindir se ejecuta con MindSpore Lite en Ascend o CPU; borde.npz con numpy (comun/mlp_numpy.py).

    python -m central.modelo_borde                 # entrena con la Gold de la central (historia, sin corridas en vivo)
    python -m central.modelo_borde --motor mindspore
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

import config as C
from central import validacion as V
from comun.mlp_numpy import MLP

FEATURES_BORDE = ["nivel_cm", "nivel_lag15", "nivel_lag30", "nivel_lag60", "subida_15min_cm", "subida_30min_cm",
                  "lluvia_15m_mm", "lluvia_30m_mm", "lluvia_1h_mm", "lluvia_3h_mm", "lluvia_6h_mm", "lluvia_24h_mm",
                  "lluvia_72h_mm", "lluvia_ant1d_mm", "prob_flujo_regional", "vib_nivel",
                  "arriba_nivel_cm", "arriba_subida_15min_cm", "arriba_vib_nivel", "tiene_arriba"]
COLUMNAS_ARCHIVO = FEATURES_BORDE + [f"obj_{m}min" for m in C.HORIZONTES_MIN] + ["bloque", "evento", "node_id", "ts"]
MAX_FILAS = 150_000        # bloques de eventos completos al azar hasta este tope (entrenar en minutos, no horas)


def datos_entrenamiento(serie: pd.DataFrame | None = None, semilla: int = 0) -> pd.DataFrame:
    """Gold preparada (central.modelo.preparar) con las variables de borde y los objetivos de todos los horizontes."""
    from central import modelo as M
    if serie is None:
        from comun import almacen
        from simulacion.control import fin_historia
        serie = almacen.consultar("SELECT * FROM gold_serie_5min")
        fin = fin_historia()
        if fin is not None:
            fin = fin.tz_convert("UTC") if fin.tzinfo else fin.tz_localize("UTC")
            serie = serie[pd.to_datetime(serie["ts"], utc=True) <= fin]
    df = M.preparar(serie)
    df["tiene_arriba"] = df["arriba_nivel_cm"].notna().astype(float)
    for c in ("arriba_nivel_cm", "arriba_subida_15min_cm", "arriba_vib_nivel", "subida_15min_cm"):
        df[c] = df[c].fillna(0.0)
    obj = [f"obj_{m}min" for m in C.HORIZONTES_MIN]
    df = df.dropna(subset=["nivel_cm", "nivel_lag60", *obj])
    if "sin_datos" in df:
        df = df[~df["sin_datos"].astype(bool)]
    # muestreo por BLOQUES enteros (no por filas): conserva la proporción real de crecidas y la continuidad de cada
    # evento, para que las métricas sean comparables con las del modelo principal (falencia C6)
    if len(df) > MAX_FILAS:
        tam = df.groupby("bloque").size().sample(frac=1.0, random_state=semilla)
        elegidos = tam.index[tam.cumsum() <= MAX_FILAS]
        df = df[df["bloque"].isin(elegidos)]
    return df.sort_values(["node_id", "ts"]).reset_index(drop=True)


# ------------------------------------------------------------------------------------------------- motores
def _entrenar_sklearn(X: np.ndarray, Y: np.ndarray, semilla: int = 0) -> MLP:
    from sklearn.neural_network import MLPRegressor
    media, escala = np.nanmean(X, 0), np.nanstd(X, 0)
    escala = np.where(escala == 0, 1, escala)
    Xn = (np.nan_to_num(X) - media) / escala
    reg = MLPRegressor(hidden_layer_sizes=C.HUAWEI["capas_ocultas"], activation="relu", alpha=1e-4,
                       learning_rate_init=1e-3, max_iter=200, early_stopping=True, n_iter_no_change=10,
                       random_state=semilla)
    reg.fit(Xn, Y)
    return MLP(reg.coefs_, reg.intercepts_, media, escala, FEATURES_BORDE, list(C.HORIZONTES_MIN),
               meta={"motor": "scikit-learn MLPRegressor"})


def _entrenar_mindspore(X: np.ndarray, Y: np.ndarray, semilla: int = 0, epocas: int = 40):
    """Mismo perceptrón en MindSpore. Devuelve (MLP numpy con los mismos pesos, red MindSpore para exportar)."""
    import mindspore as ms
    from mindspore import nn, ops

    ms.set_seed(semilla)
    media, escala = np.nanmean(X, 0), np.nanstd(X, 0)
    escala = np.where(escala == 0, 1, escala)
    Xn = ((np.nan_to_num(X) - media) / escala).astype(np.float32)
    Y = Y.astype(np.float32)
    capas, ent = [], X.shape[1]
    for h in C.HUAWEI["capas_ocultas"]:
        capas += [nn.Dense(ent, h), nn.ReLU()]
        ent = h
    capas.append(nn.Dense(ent, Y.shape[1]))
    red = nn.SequentialCell(capas)
    perdida = nn.MSELoss()
    opt = nn.Adam(red.trainable_params(), learning_rate=1e-3, weight_decay=1e-4)
    grad = ms.value_and_grad(lambda x, y: perdida(red(x), y), None, opt.parameters)

    def paso(x, y):
        valor, g = grad(x, y)
        opt(g)
        return valor

    rng = np.random.default_rng(semilla)
    for _ in range(epocas):
        idx = rng.permutation(len(Xn))
        for i in range(0, len(idx), 512):
            b = idx[i:i + 512]
            paso(ms.Tensor(Xn[b]), ms.Tensor(Y[b]))
    densas = [c for c in red.cells() if isinstance(c, nn.Dense)]
    # nn.Dense guarda W como (salida, entrada): se traspone para el formato numpy (entrada, salida)
    mlp = MLP([d.weight.asnumpy().T for d in densas], [d.bias.asnumpy() for d in densas], media, escala,
              FEATURES_BORDE, list(C.HORIZONTES_MIN), meta={"motor": f"MindSpore {ms.__version__}"})
    # el gateway puede correr el modelo con numpy: se comprueba que dé lo mismo que la red de MindSpore
    muestra = Xn[:512]
    dif = np.abs(red(ms.Tensor(muestra)).asnumpy() - mlp.capas(muestra)).max()
    mlp.meta["equivalencia_numpy_max_cm"] = float(dif)
    _ = ops  # (ops se importa para fallar temprano si la instalación de MindSpore está incompleta)
    return mlp, red


def _ic_bloques(rojo: np.ndarray, alarma: np.ndarray, grupos: np.ndarray, n: int = 300, semilla: int = 0) -> dict:
    """IC 95 % de precisión y detección remuestreando BLOQUES de eventos (no filas: las filas de un evento no son
    independientes). Con pocos instantes en rojo, el intervalo es ancho: hay que informarlo junto a la cifra."""
    d = pd.DataFrame({"g": grupos, "vp": rojo & alarma, "fp": ~rojo & alarma, "fn": rojo & ~alarma})
    c = d.groupby("g")[["vp", "fp", "fn"]].sum().to_numpy(float)
    rng = np.random.default_rng(semilla)
    prec, det = [], []
    for _ in range(n):
        s = c[rng.integers(0, len(c), len(c))].sum(0)
        if s[0] + s[1] > 0:
            prec.append(s[0] / (s[0] + s[1]))
        if s[0] + s[2] > 0:
            det.append(s[0] / (s[0] + s[2]))
    q = lambda v: [float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))] if v else [float("nan")] * 2  # noqa: E731
    return {"precision": q(prec), "deteccion": q(det), "bloques": int(len(c))}


def _metricas_por_evento(df: pd.DataFrame, alarmas: dict, rojo_cm: float) -> dict:
    """Por crecida (bloque y sensor): ¿el «rojo pronosticado» a 15–60 min se encendió ANTES del primer rojo real, y
    cuántos minutos antes, sin apagarse? Y en los bloques sin rojo, ¿hubo una falsa alarma sostenida (≥ 3 instantes)?"""
    accion = np.zeros(len(df), bool)
    for m, a in alarmas.items():
        if m <= 60:
            accion |= a
    # sin node_id o ts (datos armados a mano): un solo sensor y una lectura cada 5 min, en el orden de las filas
    nodo = df["node_id"].to_numpy() if "node_id" in df else np.zeros(len(df), int)
    ts = (pd.to_datetime(df["ts"], utc=True).to_numpy() if "ts" in df
          else pd.Timestamp("2000-01-01", tz="UTC") + pd.to_timedelta(np.arange(len(df)) * 5, unit="min"))
    d = pd.DataFrame({"g": df["bloque"].to_numpy(), "n": nodo, "ts": pd.to_datetime(ts, utc=True),
                      "rojo": df["nivel_cm"].to_numpy(float) >= rojo_cm, "alarma": accion})
    antic, crecidas, anticipadas, sin_rojo, falsas = [], 0, 0, 0, 0
    for _, s in d.groupby(["g", "n"], sort=False):
        s = s.sort_values("ts")
        r, al = s["rojo"].to_numpy(), s["alarma"].to_numpy()
        if not r.any():
            sin_rojo += 1
            corrida = max((len(x) for x in "".join("1" if v else "0" for v in al).split("0")), default=0)
            falsas += corrida >= 3
            continue
        crecidas += 1
        i_r = int(np.argmax(r))
        i = i_r
        while i > 0 and al[i - 1]:
            i -= 1
        if i < i_r:
            anticipadas += 1
            antic.append((s["ts"].iloc[i_r] - s["ts"].iloc[i]).total_seconds() / 60)
    return {"crecidas": crecidas, "crecidas_anticipadas": anticipadas,
            "anticipacion_mediana_min": round(float(np.median(antic)), 1) if antic else None,
            "bloques_sin_rojo": sin_rojo, "bloques_con_falsa_alarma": int(falsas)}


def _umbral_interno(rojo: np.ndarray, pred: np.ndarray, rojo_cm: float) -> float:
    """Umbral F-beta elegido solo con datos de entrenamiento. Sin instantes en rojo para aprender (puede pasar con
    pocas crecidas), se usa el umbral físico de la alerta roja: nunca información del pliegue que se mide."""
    from central.modelo import umbral_alerta
    if rojo.sum() == 0:
        return float(rojo_cm)
    u = umbral_alerta(rojo, pred)
    return float(u) if np.isfinite(u) else float(rojo_cm)


def _bloques_con_rojo(df: pd.DataFrame, rojo_cm: float) -> np.ndarray:
    """1 si el bloque tiene algún instante en rojo (ahora o en cualquier horizonte): para repartir las pocas crecidas
    entre los pliegues (StratifiedGroupKFold) en vez de dejar pliegues sin ninguna."""
    obj = [f"obj_{m}min" for m in C.HORIZONTES_MIN]
    alto = (df["nivel_cm"].to_numpy(float)[:, None] + df[obj].to_numpy(float)).max(1) >= rojo_cm
    alto |= df["nivel_cm"].to_numpy(float) >= rojo_cm
    return pd.Series(alto).groupby(df["bloque"].to_numpy()).transform("max").to_numpy().astype(int)


def validar_anidado(df: pd.DataFrame | None = None, motor: str = "sklearn", n_pliegues: int = 5, n_internos: int = 3,
                    verbose: bool = True, detalle: bool = False) -> dict:
    """Validación ANIDADA por eventos del modelo de borde (lo que faltaba para que las métricas no sean optimistas).

    Pliegues externos: StratifiedGroupKFold por bloques (los bloques con crecida se reparten entre pliegues). En cada
    pliegue externo:
      1. pliegues internos (solo entrenamiento) → predicciones internas → umbral F-beta de cada horizonte;
      2. modelo entrenado con TODO el entrenamiento → predice el pliegue externo;
      3. la alarma del pliegue externo usa el umbral del paso 1, que nunca vio ese pliegue.
    Con las mismas predicciones externas se calcula también la regla anterior («umbral con los otros pliegues», que
    tenía una fuga pequeña: esas predicciones vienen de modelos que sí entrenaron con el pliegue medido) y la
    optimista (un umbral con todo), para mostrar cuánto bajan las cifras.
    """
    from sklearn.model_selection import StratifiedGroupKFold

    from central.modelo import umbral_alerta
    motor = motor_disponible(motor)
    df = datos_entrenamiento() if df is None else df.reset_index(drop=True)
    X = df[FEATURES_BORDE].to_numpy(float)
    obj = [f"obj_{m}min" for m in C.HORIZONTES_MIN]
    Y = df[obj].to_numpy(float)
    nivel = df["nivel_cm"].to_numpy(float)
    grupos = df["bloque"].to_numpy()
    rojo_cm = C.ALERTA["rojo"]["nivel_cm"]
    estrato = _bloques_con_rojo(df, rojo_cm)
    entrenar_uno = (lambda a, b: _entrenar_mindspore(a, b)[0]) if motor == "mindspore" else _entrenar_sklearn
    hz = list(C.HORIZONTES_MIN)
    k = min(n_pliegues, len(np.unique(grupos)))
    externo = np.full_like(Y, np.nan)
    pliegue = np.full(len(X), -1)
    u_int = np.full((k, len(hz)), np.nan)
    t0 = time.time()
    for f, (tr, te) in enumerate(StratifiedGroupKFold(n_splits=k).split(X, estrato, grupos)):
        interna = np.full((len(tr), len(hz)), np.nan)
        ki = min(n_internos, len(np.unique(grupos[tr])))
        for a, b in StratifiedGroupKFold(n_splits=ki).split(X[tr], estrato[tr], grupos[tr]):
            interna[b] = entrenar_uno(X[tr][a], Y[tr][a]).predecir(X[tr][b])
        for j in range(len(hz)):
            real_tr = nivel[tr] + Y[tr, j]
            u_int[f, j] = _umbral_interno(real_tr >= rojo_cm, nivel[tr] + interna[:, j], rojo_cm)
        externo[te] = entrenar_uno(X[tr], Y[tr]).predecir(X[te])
        pliegue[te] = f
        if verbose:
            print(f"  pliegue {f + 1}/{k}: {int(estrato[te].max(initial=0))} con crecida · "
                  f"umbrales {', '.join(f'{m} min {u:.0f} cm' for m, u in zip(hz, u_int[f]))} · {time.time() - t0:.0f} s")
    metricas, alarmas = {}, {}
    for j, m in enumerate(hz):
        real = nivel + Y[:, j]
        pred = nivel + externo[:, j]
        rojo = real >= rojo_cm
        alarma = pred >= u_int[pliegue, j]
        alarmas[m] = alarma
        # regla anterior (otros pliegues) y optimista, con las mismas predicciones externas
        otros = np.zeros(len(pred), bool)
        for f in range(k):
            en_f = pliegue == f
            otros[en_f] = pred[en_f] >= _umbral_interno(rojo[~en_f], pred[~en_f], rojo_cm)
        u_todo = umbral_alerta(rojo, pred)
        a = V.metricas_clasificacion(rojo, pred, alarma)
        a_otros = V.metricas_clasificacion(rojo, pred, otros)
        a_opt = V.metricas_clasificacion(rojo, pred, pred >= u_todo)
        e = np.abs(pred - real)
        metricas[f"{m}min"] = {
            "MAE_cm": float(e.mean()), "precision": a["precision"], "deteccion": a["deteccion_POD"], "CSI": a["CSI"],
            "pr_auc": a["pr_auc"], "instantes_rojo": a["eventos"], "umbrales_por_pliegue_cm": u_int[:, j].tolist(),
            "ic95": _ic_bloques(rojo, alarma, grupos),
            "otros_pliegues": {"precision": a_otros["precision"], "deteccion": a_otros["deteccion_POD"],
                               "CSI": a_otros["CSI"]},
            "optimista": {"precision": a_opt["precision"], "deteccion": a_opt["deteccion_POD"], "CSI": a_opt["CSI"]}}
        if verbose:
            ic = metricas[f"{m}min"]["ic95"]
            print(f"  {m:>3} min | anidada: precisión {a['precision']:.1%} [{ic['precision'][0]:.0%}–"
                  f"{ic['precision'][1]:.0%}], detección {a['deteccion_POD']:.1%} [{ic['deteccion'][0]:.0%}–"
                  f"{ic['deteccion'][1]:.0%}], CSI {a['CSI']:.3f} · otros pliegues {a_otros['precision']:.1%} / "
                  f"{a_otros['deteccion_POD']:.1%} · optimista {a_opt['precision']:.1%} / {a_opt['deteccion_POD']:.1%}")
    por_evento = _metricas_por_evento(df, alarmas, rojo_cm)
    if verbose:
        print(f"  por crecida: {por_evento['crecidas_anticipadas']}/{por_evento['crecidas']} anticipadas (mediana "
              f"{por_evento['anticipacion_mediana_min']} min); falsas alarmas en {por_evento['bloques_con_falsa_alarma']}"
              f"/{por_evento['bloques_sin_rojo']} bloques sin rojo")
    extra = {"detalle": {"alarmas": alarmas, "pronostico_cm": nivel[:, None] + externo}} if detalle else {}
    return {**extra, "motor": motor if motor != "sklearn" else "scikit-learn MLPRegressor",
            "calculado": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
            "validacion": f"anidada: StratifiedGroupKFold({k}) externo × StratifiedGroupKFold({n_internos}) interno por "
                          f"bloques de eventos; umbral F-beta (beta = {C.MODELO_UMBRAL['beta']}) elegido solo con "
                          "pliegues internos; sin rojo para aprender → umbral físico; IC 95 % por remuestreo de bloques",
            "filas": int(len(df)), "bloques": int(len(np.unique(grupos))),
            "bloques_con_crecida": int(pd.Series(estrato).groupby(grupos).max().sum()),
            "metricas": metricas, "por_evento": por_evento, "segundos": round(time.time() - t0, 1),
            "nota": "Nivel simulado salvo que la Gold traiga datos de terreno (config.MODO = 'terreno'). Con pocas "
                    "crecidas los IC son anchos: informar la cifra junto a su intervalo."}


def motor_disponible(pedido: str = "auto") -> str:
    if pedido in ("auto", "mindspore"):
        try:
            import mindspore  # noqa: F401
            return "mindspore"
        except ImportError:
            if pedido == "mindspore":
                raise SystemExit("MindSpore no está instalado (requirements-huawei.txt; Python 3.9–3.11)")
    return "sklearn"


def entrenar(motor: str = "auto", df: pd.DataFrame | None = None, n_pliegues: int = 5, guardar: bool = True,
             verbose: bool = True) -> dict:
    """Validación por eventos (GroupKFold por bloques, como el modelo principal) y modelo final exportado."""
    from central.modelo import umbral_alerta
    motor = motor_disponible(motor)
    df = datos_entrenamiento() if df is None else df
    X = df[FEATURES_BORDE].to_numpy(float)
    obj = [f"obj_{m}min" for m in C.HORIZONTES_MIN]
    Y = df[obj].to_numpy(float)
    nivel = df["nivel_cm"].to_numpy(float)
    grupos = df["bloque"].to_numpy()
    rojo_cm = C.ALERTA["rojo"]["nivel_cm"]
    entrenar_uno = (lambda a, b: _entrenar_mindspore(a, b)[0]) if motor == "mindspore" else _entrenar_sklearn
    oof = np.full_like(Y, np.nan)
    pliegue = np.full(len(X), -1)
    k = min(n_pliegues, len(np.unique(grupos)))
    for f, (tr, te) in enumerate(GroupKFold(n_splits=k).split(X, Y, grupos)):
        oof[te] = entrenar_uno(X[tr], Y[tr]).predecir(X[te])
        pliegue[te] = f
    metricas, umbrales, alarmas = {}, {}, {}
    for j, m in enumerate(C.HORIZONTES_MIN):
        real = nivel + Y[:, j]
        pred = nivel + oof[:, j]
        rojo = real >= rojo_cm
        u = umbral_alerta(rojo, pred)            # el del modelo final (con todas las predicciones fuera de pliegue)
        umbrales[m] = u
        # Umbral SIN FUGA (falencia de las métricas optimistas): para medir cada pliegue, el umbral se elige con las
        # predicciones fuera de pliegue de los OTROS pliegues; el pliegue medido nunca participa en elegir su umbral.
        alarma = np.zeros(len(pred), bool)
        u_pl = []
        for f in range(k):
            en_f = pliegue == f
            uf = umbral_alerta(rojo[~en_f], pred[~en_f])
            uf = uf if np.isfinite(uf) else u
            alarma[en_f] = pred[en_f] >= uf
            u_pl.append(float(uf))
        alarmas[m] = alarma
        a = V.metricas_clasificacion(rojo, pred, alarma)
        a_opt = V.metricas_clasificacion(rojo, pred, pred >= u)
        e = np.abs(pred - real)
        metricas[f"{m}min"] = {"MAE_cm": float(e.mean()), "MAE_eventos_cm": float(e[df["evento"].to_numpy()].mean()),
                               "umbral_cm": u, "umbrales_por_pliegue_cm": u_pl,
                               "precision": a["precision"], "deteccion": a["deteccion_POD"],
                               "CSI": a["CSI"], "pr_auc": a["pr_auc"], "instantes_rojo": a["eventos"],
                               "ic95": _ic_bloques(rojo, alarma, grupos),
                               "optimista": {"precision": a_opt["precision"], "deteccion": a_opt["deteccion_POD"],
                                             "CSI": a_opt["CSI"]}}
        if verbose:
            ic = metricas[f"{m}min"]["ic95"]
            print(f"  {m:>3} min | MAE {metricas[f'{m}min']['MAE_cm']:.2f} cm · rojo: precisión {a['precision']:.1%} "
                  f"[{ic['precision'][0]:.0%}–{ic['precision'][1]:.0%}], detección {a['deteccion_POD']:.1%} "
                  f"[{ic['deteccion'][0]:.0%}–{ic['deteccion'][1]:.0%}], CSI {a['CSI']:.3f} "
                  f"(optimista: {a_opt['precision']:.1%} / {a_opt['deteccion_POD']:.1%})")
    por_evento = _metricas_por_evento(df, alarmas, rojo_cm)
    if verbose:
        print(f"  por crecida: {por_evento['crecidas_anticipadas']}/{por_evento['crecidas']} anticipadas (mediana "
              f"{por_evento['anticipacion_mediana_min']} min); falsas alarmas en {por_evento['bloques_con_falsa_alarma']}"
              f"/{por_evento['bloques_sin_rojo']} bloques sin rojo")
    t0 = time.time()
    red = None
    if motor == "mindspore":
        final, red = _entrenar_mindspore(X, Y)
    else:
        final = _entrenar_sklearn(X, Y)
    final.umbrales_cm = umbrales
    final.meta |= {"entrenado": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "filas": int(len(df)),
                   "validacion": f"GroupKFold({k}) por bloques de eventos; umbral F-beta (beta = {C.MODELO_UMBRAL['beta']}) "
                                 "elegido sin fuga (con los otros pliegues); IC 95 % por remuestreo de bloques",
                   "metricas": metricas, "por_evento": por_evento,
                   "perfil_base": {"id": "quebrada", "rojo_cm": rojo_cm,
                                   "unidades": "cm, mm y minutos de la quebrada piloto (comun/perfiles.py)"},
                   "segundos_entrenamiento_final": round(time.time() - t0, 1),
                   "nota": "Nivel simulado salvo que la Gold traiga datos de terreno (config.MODO = 'terreno')."}
    if guardar:
        d = C.HUAWEI["modelo_borde_dir"]
        d.mkdir(parents=True, exist_ok=True)
        final.guardar(d / "borde.npz")
        if red is not None:
            import mindspore as ms
            ms.export(red, ms.Tensor(np.zeros((1, len(FEATURES_BORDE)), np.float32)), file_name=str(d / "borde"),
                      file_format="MINDIR")
        (d / "metricas.json").write_text(json.dumps(final.meta, indent=2, ensure_ascii=False, default=float), "utf-8")
        if verbose:
            print(f"  modelo de borde ({final.meta['motor']}) en {d}")
    return final.meta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--motor", choices=("auto", "mindspore", "sklearn"), default="auto")
    ap.add_argument("--pliegues", type=int, default=5)
    ap.add_argument("--exportar", metavar="ARCHIVO.parquet",
                    help="solo guarda los datos de entrenamiento (para ModelArts o la Orange Pi) y termina")
    ap.add_argument("--datos", metavar="ARCHIVO.parquet", help="entrena desde ese archivo, sin la base PostgreSQL")
    ap.add_argument("--anidada", action="store_true",
                    help="solo la validación anidada: escribe metricas_anidada.json y no toca el modelo guardado")
    a = ap.parse_args()
    if a.anidada:
        r = validar_anidado(pd.read_parquet(a.datos) if a.datos else None, a.motor, a.pliegues)
        d = C.HUAWEI["modelo_borde_dir"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "metricas_anidada.json").write_text(json.dumps(r, indent=2, ensure_ascii=False, default=float), "utf-8")
        print(f"  → {d / 'metricas_anidada.json'}")
        return
    if a.exportar:
        df = datos_entrenamiento()
        df[COLUMNAS_ARCHIVO].to_parquet(a.exportar, index=False, compression="zstd")
        print(f"{len(df)} filas, {df['bloque'].nunique()} bloques → {a.exportar}")
        return
    entrenar(a.motor, df=pd.read_parquet(a.datos) if a.datos else None, n_pliegues=a.pliegues)


if __name__ == "__main__":
    main()


def _leer_json(ruta) -> dict | None:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def estado(repeticiones: int = 200) -> dict:
    """Estado del modelo de borde para el visualizador (Científico / Tesista): motor, métricas, formatos exportados,
    backends disponibles en ESTE equipo y latencia de una inferencia + explicación en numpy (CPU)."""
    import importlib.util
    d = C.HUAWEI["modelo_borde_dir"]
    npz, mindir = d / "borde.npz", d / "borde.mindir"
    out = {"existe": npz.exists(), "mindir": mindir.exists(), "backend_configurado": C.HUAWEI["backend_borde"],
           "mindspore_instalado": importlib.util.find_spec("mindspore") is not None,
           "mindspore_lite_instalado": importlib.util.find_spec("mindspore_lite") is not None}
    if not npz.exists():
        return out | {"aviso": "sin modelo de borde: python -m central.modelo_borde"}
    m = MLP.cargar(npz)
    x = np.zeros((1, len(m.features)), np.float32) + m.media
    t0 = time.perf_counter()
    for _ in range(repeticiones):
        m.predecir(x)
    ms_pred = (time.perf_counter() - t0) * 1000 / repeticiones
    t0 = time.perf_counter()
    for _ in range(max(1, repeticiones // 20)):
        m.atribuciones(x, 1)
    ms_exp = (time.perf_counter() - t0) * 1000 / max(1, repeticiones // 20)
    from comun import perfiles as PF
    # Cifras que se informan (formulario, presentación, video): las de la validación ANIDADA, si está calculada. La
    # validación simple del modelo publicado (umbral con los otros pliegues) es otra medida: se muestra aparte, rotulada.
    anidada = _leer_json(d / "metricas_anidada.json")
    publicado = {"validacion": m.meta.get("validacion"), "metricas": m.meta.get("metricas"),
                 "por_evento": m.meta.get("por_evento")}
    informe = anidada or publicado
    return out | {"motor": m.meta.get("motor"), "entrenado": m.meta.get("entrenado"), "filas": m.meta.get("filas"),
                  "validacion": informe.get("validacion"), "metricas": informe.get("metricas"),
                  "por_evento": informe.get("por_evento"),
                  "cifras": ({"fuente": "validación anidada", "motor": anidada.get("motor"),
                              "calculado": anidada.get("calculado")} if anidada else
                             {"fuente": "validación del modelo publicado"}),
                  "modelo_publicado": publicado if anidada else None,
                  "comparacion_reglas": (_leer_json(d / "comparacion_reglas.json") or {}).get("por_metodo"),
                  "perfil_activo": PF.obtener().id,
                  "perfiles": PF.resumen(),
                  "variables": m.features, "horizontes": m.horizontes, "umbrales_cm": m.umbrales_cm,
                  "parametros": int(sum(w.size for w in m.pesos) + sum(b.size for b in m.sesgos)),
                  "latencia_cpu_numpy_ms": round(ms_pred, 4), "latencia_explicacion_cpu_ms": round(ms_exp, 3),
                  "nota": "Latencia medida en este equipo (CPU, numpy). La de Ascend se mide en la Orange Pi AIpro "
                          "(docs/HUAWEI.md §5)."}
