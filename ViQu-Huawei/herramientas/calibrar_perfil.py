"""Calibra (reentrena) el modelo de borde para un perfil de sitio: una maqueta u otra región (comun/perfiles.py).

El modelo base NO cambia: sigue sirviendo a la quebrada real tal cual. Para el sitio se aprende, por horizonte,

    Δnivel_sitio = a · Δmodelo · escala_nivel + b + Σ c_j · x_j        (x_j: variables del modelo, ridge)
    rojo pronosticado  ⇔  nivel + Δnivel_sitio ≥ umbral_sitio           (umbral F-beta, config.MODELO_UMBRAL)

con sesiones del sitio: simuladas con la física de la maqueta (simulacion/maqueta.py) y/o grabadas por el gateway del
kit (Bronze en Parquet). Cada maqueta distinta (otra poza, otro orificio) es otro perfil con su propia calibración:
volver a calibrar es correr esta herramienta con sus sesiones.

Validación: las sesiones se separan por sesión (70 % para ajustar, 30 % para medir) y se informa, para el modelo
base sin calibrar y para el calibrado: precisión, detección y CSI del rojo por horizonte, y la ANTICIPACIÓN (segundos
entre el primer «rojo pronosticado» y el rojo real) en cada crecida de prueba y en el guion de la demostración.

    python -m herramientas.calibrar_perfil --perfil maqueta                     # 400 sesiones simuladas
    python -m herramientas.calibrar_perfil --perfil maqueta --bronze datos/bronze --mezclar
"""
from __future__ import annotations

import argparse
import json
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

import config as C
from central import validacion as V
from comun import perfiles as PF
from comun.mlp_numpy import MLP
from gateway.inferencia_borde import HORIZONTE_ACCION_MAX, _nivel_hace, variables_estado
from simulacion import maqueta as MQ

# variables del ajuste residual (unidades del modelo base): lo que más cambia entre una quebrada y una poza
RESIDUAL = ["nivel_cm", "subida_15min_cm", "subida_30min_cm", "lluvia_15m_mm", "lluvia_1h_mm", "arriba_nivel_cm",
            "arriba_subida_15min_cm", "vib_nivel"]
ALFA_RIDGE = 1.0


# ------------------------------------------------------------------------------------------------- sesiones → filas
def sesion_simulada(semilla: int, geo: MQ.Geometria, tramos=None) -> pd.DataFrame:
    """Una sesión de la maqueta virtual cada 5 s: nivel medido de N03 y N01, lluvia, vibración y nivel verdadero."""
    rng = np.random.default_rng(semilla)
    m = MQ.MaquetaVirtual(geo, semilla=semilla)
    filas = []
    for t, _tr, lect, h_real in MQ.recorrer(tramos or MQ.sesion_azar(rng), m):
        n3, n1 = lect.get(MQ.N03), lect.get(MQ.N01)
        if n3 is None:
            break                                              # sesión sin sensor de salida: termina
        filas.append({"t": t, "n03": n3["nivel_cm"], "n01": n1["nivel_cm"] if n1 else np.nan,
                      "lluvia_mm": n3["lluvia_mm"], "vib": n3["vib"], "real": h_real})
    return pd.DataFrame(filas)


def sesiones_bronze(carpeta: Path, altura_cm: float) -> list[pd.DataFrame]:
    """Sesiones grabadas por el gateway del kit (Bronze): una sesión por corte de más de 2 min sin tramas."""
    archivos = sorted(Path(carpeta).rglob("*.parquet"))
    if not archivos:
        return []
    df = pd.concat([pd.read_parquet(a) for a in archivos], ignore_index=True)
    df = df[df["distancia_cm"] != 0xFFFF]
    df["nivel"] = altura_cm - df["distancia_cm"].astype(float)
    n3 = df[df["node_id"] == MQ.N03].sort_values("timestamp")
    n1 = df[df["node_id"] == MQ.N01].sort_values("timestamp")[["timestamp", "nivel"]].rename(columns={"nivel": "n01"})
    if n3.empty:
        return []
    s = pd.merge_asof(n3, n1, on="timestamp", direction="backward", tolerance=15)
    s["sesion"] = (s["timestamp"].diff() > 120).cumsum()
    out = []
    for _, g in s.groupby("sesion"):
        if len(g) < 60:
            continue
        g = g.assign(t=g["timestamp"] - g["timestamp"].iloc[0], n03=g["nivel"], lluvia_mm=g["lluvia_mm"],
                     vib=g["vib_nivel"])
        g["real"] = g["n03"].rolling(3, center=True, min_periods=1).median()     # «verdad» = nivel medido suavizado
        out.append(g[["t", "n03", "n01", "lluvia_mm", "vib", "real"]].reset_index(drop=True))
    return out


def filas_de_sesion(ses: pd.DataFrame, perfil: PF.Perfil, horizontes) -> pd.DataFrame:
    """Variables del modelo (unidades base) en cada lectura, como las calcularía el gateway, y el nivel real futuro."""
    et = perfil.escala_tiempo
    ventana_subida = 900 * et
    niv, n1s, lluv = deque(maxlen=120), deque(maxlen=120), []
    suave, suave1 = None, None
    real = dict(zip(np.round(ses["t"].to_numpy(), 1), ses["real"].to_numpy()))
    filas = []
    for r in ses.itertuples():
        suave = r.n03 if suave is None else 0.5 * suave + 0.5 * r.n03          # ≈ el filtro de Kalman del gateway
        niv.append((r.t, suave))
        lluv.append((r.t, r.lluvia_mm))
        ar = None
        if not np.isnan(r.n01):
            suave1 = r.n01 if suave1 is None else 0.5 * suave1 + 0.5 * r.n01
            n1s.append((r.t, suave1))
            p1 = _nivel_hace(n1s, r.t, ventana_subida, 2 * MQ.INTERVALO_LECTURA_S)
            ar = {"nivel_cm": suave1, "subida_15min": suave1 - p1 if p1 is not None else 0.0, "vib_nivel": 0}
        p = _nivel_hace(niv, r.t, ventana_subida, 2 * MQ.INTERVALO_LECTURA_S)
        v = variables_estado(list(niv), lluv, r.t, perfil, suave - p if p is not None else 0.0, r.vib, ar)
        if v is None:
            continue
        fila = {**v, "t": r.t, "real_ahora": r.real}
        for h in horizontes:
            fila[f"real_{h}"] = real.get(round(r.t + perfil.segundos_sitio(h), 1), np.nan)
        filas.append(fila)
    return pd.DataFrame(filas)


# ------------------------------------------------------------------------------------------------- ajuste
def _ridge(Z: np.ndarray, y: np.ndarray, alfa: float) -> tuple[np.ndarray, float]:
    mu, sd = Z.mean(0), Z.std(0)
    sd = np.where(sd == 0, 1, sd)
    Zn = (Z - mu) / sd
    A = Zn.T @ Zn + alfa * np.eye(Z.shape[1])
    w = np.linalg.solve(A, Zn.T @ (y - y.mean()))
    coef = w / sd
    return coef, float(y.mean() - mu @ coef)


MODOS = ("escala", "umbral", "recta", "residual")   # de menos a más parámetros


def ajustar(df: pd.DataFrame, mlp: MLP, perfil: PF.Perfil, modo: str = "residual") -> dict:
    """Calibración por horizonte y umbral de rojo del sitio, según el modo:
      escala   sin ajuste: solo el cambio de unidades del perfil (umbral del modelo × escala_nivel);
      umbral   solo se elige de nuevo el umbral de rojo con las sesiones del sitio;
      recta    Δsitio = a·Δmodelo·escala + b, y umbral;
      residual recta + ridge sobre algunas variables (lo que el modelo de la quebrada no ve en la poza), y umbral."""
    from central.modelo import umbral_alerta
    D = mlp.predecir(df[mlp.features].to_numpy(np.float32))
    nivel = df["_nivel_sitio"].to_numpy(float)
    rojo_cm = perfil.rojo_cm()
    out = {}
    for j, h in enumerate(mlp.horizontes):
        ok = df[f"real_{h}"].notna().to_numpy()
        dsit = D[ok, j] * perfil.escala_nivel
        y = df.loc[ok, f"real_{h}"].to_numpy(float) - nivel[ok]
        a, b, coef_r = 1.0, 0.0, None
        if modo == "recta":
            A = np.column_stack([dsit, np.ones_like(dsit)])
            a, b = (float(v) for v in np.linalg.lstsq(A, y, rcond=None)[0])
        elif modo == "residual":
            Z = np.column_stack([dsit, df.loc[ok, RESIDUAL].to_numpy(float)])
            coef, b = _ridge(Z, y, ALFA_RIDGE)
            a, coef_r = float(coef[0]), [float(c) for c in coef[1:]]
        pred = nivel[ok] + a * dsit + b + (df.loc[ok, RESIDUAL].to_numpy(float) @ np.array(coef_r) if coef_r else 0)
        if modo == "escala":
            u = float(mlp.umbrales_cm.get(h, PF.BASE_ROJO_CM)) * perfil.escala_nivel
        else:
            u = float(umbral_alerta(df.loc[ok, f"real_{h}"].to_numpy() >= rojo_cm, pred))
            if not np.isfinite(u):
                u = float(mlp.umbrales_cm.get(h, PF.BASE_ROJO_CM)) * perfil.escala_nivel
        out[str(h)] = {"modo": modo, "a": a, "b": b, "umbral_cm": round(u, 3)}
        if coef_r:
            out[str(h)]["residual"] = {"variables": RESIDUAL, "coef": coef_r}
    return out


def puntaje(r: dict) -> int:
    """Lo que importa al operar, por crecida: anticipadas − falsas alarmas."""
    return int(r["crecidas_anticipadas"] - r["falsas_alarmas"])


def elegir_cv(dev: list[pd.DataFrame], mlp: MLP, perfil: PF.Perfil, k: int = 5, semilla: int = 0) -> dict:
    """Validación cruzada por sesión (k pliegues) sobre las sesiones de desarrollo:
      1. por horizonte, el modo con mejor CSI medio fuera de pliegue (empate: el más simple);
      2. adopción: la calibración elegida se usa solo si suma más (anticipadas − falsas alarmas) fuera de pliegue que
         el perfil sin calibrar."""
    idx = np.random.default_rng(semilla).permutation(len(dev))
    pliegues = [idx[i::k] for i in range(k)]
    csi = {m: {h: [] for h in mlp.horizontes} for m in MODOS}
    for p in pliegues:
        prueba = [dev[i] for i in p]
        aj = pd.concat([dev[i] for i in idx if i not in set(p)], ignore_index=True)
        for m in MODOS:
            r = evaluar(prueba, mlp, perfil, ajustar(aj, mlp, perfil, m))["por_horizonte"]
            for h in mlp.horizontes:
                v = r[str(h)]["CSI"]
                csi[m][h].append(v if v == v else 0.0)
    tabla = {str(h): {m: round(float(np.mean(csi[m][h])), 3) for m in MODOS} for h in mlp.horizontes}
    elegido = {str(h): max(MODOS, key=lambda m: (tabla[str(h)][m], -MODOS.index(m))) for h in mlp.horizontes}
    p_sin = p_con = 0
    for p in pliegues:
        prueba = [dev[i] for i in p]
        aj = pd.concat([dev[i] for i in idx if i not in set(p)], ignore_index=True)
        p_sin += puntaje(evaluar(prueba, mlp, perfil, None))
        p_con += puntaje(evaluar(prueba, mlp, perfil, ajustar_elegido(aj, mlp, perfil, elegido)))
    return {"elegido": elegido, "csi": tabla, "puntaje_sin": p_sin, "puntaje_con": p_con, "adoptada": p_con > p_sin}


def ajustar_elegido(df: pd.DataFrame, mlp: MLP, perfil: PF.Perfil, elegido: dict) -> dict:
    por_modo = {m: ajustar(df, mlp, perfil, m) for m in set(elegido.values())}
    return {h: por_modo[m][h] for h, m in elegido.items()}


def predecir(df: pd.DataFrame, mlp: MLP, perfil: PF.Perfil, horizontes_cal: dict | None) -> dict[int, np.ndarray]:
    """Nivel pronosticado del sitio por horizonte, con o sin calibración (sin ella: solo el cambio de escala)."""
    D = mlp.predecir(df[mlp.features].to_numpy(np.float32))
    nivel = df["_nivel_sitio"].to_numpy(float)
    out = {}
    for j, h in enumerate(mlp.horizontes):
        d = D[:, j] * perfil.escala_nivel
        c = (horizontes_cal or {}).get(str(h))
        if c:
            d = c["a"] * d + c["b"]
            if c.get("residual"):
                d = d + df[c["residual"]["variables"]].to_numpy(float) @ np.array(c["residual"]["coef"])
        out[h] = nivel + d
    return out


def umbrales(mlp: MLP, perfil: PF.Perfil, horizontes_cal: dict | None) -> dict[int, float]:
    return {h: (horizontes_cal[str(h)]["umbral_cm"] if horizontes_cal else mlp.umbrales_cm.get(h, PF.BASE_ROJO_CM)
                * perfil.escala_nivel) for h in mlp.horizontes}


def evaluar(sesiones: list[pd.DataFrame], mlp: MLP, perfil: PF.Perfil, cal: dict | None) -> dict:
    """Métricas por horizonte (todas las lecturas de prueba) y anticipación por crecida (una por sesión con rojo)."""
    df = pd.concat(sesiones, ignore_index=True)
    pred, u = predecir(df, mlp, perfil, cal), umbrales(mlp, perfil, cal)
    rojo_cm = perfil.rojo_cm()
    met = {}
    for h in mlp.horizontes:
        ok = df[f"real_{h}"].notna().to_numpy()
        real = df.loc[ok, f"real_{h}"].to_numpy() >= rojo_cm
        a = V.metricas_clasificacion(real, pred[h][ok], pred[h][ok] >= u[h])
        err = np.abs(pred[h][ok] - df.loc[ok, f"real_{h}"].to_numpy())
        met[f"{h}"] = {"etiqueta": perfil.etiqueta_horizonte(h), "precision": a["precision"],
                       "deteccion": a["deteccion_POD"], "CSI": a["CSI"], "instantes_rojo": int(real.sum()),
                       "MAE_cm": float(err.mean()) if len(err) else None}
    # Por sesión: anticipación = tiempo desde que se ENCIENDE el «rojo pronosticado» (15–60 min base) sin apagarse
    # hasta el primer rojo real; falsa alarma = sesión sin rojo real con rojo pronosticado sostenido (≥ 3 lecturas)
    antic, crecidas, anticipadas, sin_rojo, falsas = [], 0, 0, 0, 0
    for s in sesiones:
        p = predecir(s, mlp, perfil, cal)
        alarma = np.zeros(len(s), bool)
        for h in mlp.horizontes:
            if h <= HORIZONTE_ACCION_MAX:
                alarma |= p[h] >= u[h]
        real_rojo = s["real_ahora"].to_numpy() >= rojo_cm
        if not real_rojo.any():
            sin_rojo += 1
            corrida = max((len(x) for x in "".join("1" if a_ else "0" for a_ in alarma).split("0")), default=0)
            falsas += corrida >= 3
            continue
        crecidas += 1
        i_real = int(np.argmax(real_rojo))
        i = i_real
        while i > 0 and alarma[i - 1]:
            i -= 1
        dt = float(s["t"].iloc[i_real] - s["t"].iloc[i]) if alarma[i_real] or i < i_real else 0.0
        antic.append(dt)
        anticipadas += dt > 0
    return {"por_horizonte": met, "crecidas": crecidas, "crecidas_anticipadas": int(anticipadas),
            "anticipacion_mediana_s": float(np.median(antic)) if antic else None,
            "anticipacion_s": [round(a, 1) for a in antic],
            "sesiones_sin_rojo": sin_rojo, "falsas_alarmas": int(falsas)}


def guion(mlp: MLP, perfil: PF.Perfil, cal: dict | None, geo: MQ.Geometria) -> dict:
    """El guion de la demostración: ¿cuántos segundos antes del rojo real lo anticipa el modelo?"""
    ses = sesion_simulada(12345, geo, MQ.GUION)
    f = filas_de_sesion(ses, perfil, mlp.horizontes)
    r = evaluar([f], mlp, perfil, cal)
    return {"anticipacion_s": r["anticipacion_s"][0] if r["anticipacion_s"] else None,
            "rojo_real_s": float(f["t"][f["real_ahora"] >= perfil.rojo_cm()].min())
            if (f["real_ahora"] >= perfil.rojo_cm()).any() else None}


def calibrar(perfil_id: str = "maqueta", n_sesiones: int = 400, bronze: str | None = None, mezclar: bool = False,
             semilla: int = 7, guardar: bool = True, eco=print) -> dict:
    perfil = PF.obtener(perfil_id)
    mlp = MLP.cargar(C.HUAWEI["modelo_borde_dir"] / "borde.npz")
    geo = MQ.Geometria.desde_perfil(perfil)
    sesiones, fuente = [], []
    if bronze:
        reales = sesiones_bronze(Path(bronze), geo.altura_radar_cm)
        sesiones += reales
        fuente.append(f"{len(reales)} sesiones grabadas por el gateway ({bronze})")
    if not bronze or mezclar:
        sim = [sesion_simulada(semilla * 1000 + k, geo) for k in range(n_sesiones)]
        sesiones += sim
        fuente.append(f"{len(sim)} sesiones de la maqueta virtual (simulacion/maqueta.py)")
    filas = [filas_de_sesion(s, perfil, mlp.horizontes) for s in sesiones]
    filas = [f for f in filas if len(f)]
    if len(filas) < 5:
        raise SystemExit("Muy pocas sesiones con historia suficiente para calibrar")
    rng = np.random.default_rng(semilla)
    idx = rng.permutation(len(filas))
    n_dev = int(0.8 * len(filas))
    dev, pr = [filas[i] for i in idx[:n_dev]], [filas[i] for i in idx[n_dev:]]
    eco(f"Perfil «{perfil.id}»: {len(filas)} sesiones ({len(dev)} de desarrollo con validación cruzada de 5 pliegues, "
        f"{len(pr)} de prueba que no se tocan)")
    cv = elegir_cv(dev, mlp, perfil, semilla=semilla)
    elegido, tabla, adoptada = cv["elegido"], cv["csi"], cv["adoptada"]
    eco("  modo elegido por horizonte (CSI fuera de pliegue): "
        + ", ".join(f"{perfil.etiqueta_horizonte(int(h))}: {m}" for h, m in elegido.items()))
    eco(f"  por crecida, fuera de pliegue (anticipadas − falsas alarmas): sin calibrar {cv['puntaje_sin']}, calibrado "
        f"{cv['puntaje_con']} → calibración {'ADOPTADA' if adoptada else 'NO adoptada (el perfil usa solo la escala)'}")
    cal_prueba = ajustar_elegido(pd.concat(dev, ignore_index=True), mlp, perfil, elegido)
    sin = evaluar(pr, mlp, perfil, None)
    con = evaluar(pr, mlp, perfil, cal_prueba)
    for h in mlp.horizontes:
        a, b = sin["por_horizonte"][str(h)], con["por_horizonte"][str(h)]
        eco(f"  {perfil.etiqueta_horizonte(h):>18} | sin calibrar: precisión {a['precision']:.0%}, detección "
            f"{a['deteccion']:.0%} | calibrado: precisión {b['precision']:.0%}, detección {b['deteccion']:.0%}, "
            f"CSI {b['CSI']:.2f}")
    eco(f"  crecidas de prueba: {con['crecidas']}; anticipadas: calibrado {con['crecidas_anticipadas']} (mediana "
        f"{con['anticipacion_mediana_s']} s), sin calibrar {sin['crecidas_anticipadas']} (mediana "
        f"{sin['anticipacion_mediana_s']} s) · falsas alarmas en {con['sesiones_sin_rojo']} sesiones sin rojo: "
        f"calibrado {con['falsas_alarmas']}, sin calibrar {sin['falsas_alarmas']}")
    final = ajustar_elegido(pd.concat(filas, ignore_index=True), mlp, perfil, elegido)
    g_sin, g_con = guion(mlp, perfil, None, geo), guion(mlp, perfil, final, geo)
    eco(f"  guion de la demo: rojo real a los {g_con['rojo_real_s']} s; anticipación sin calibrar "
        f"{g_sin['anticipacion_s']} s, calibrado {g_con['anticipacion_s']} s")
    datos = {"perfil": perfil.id, "modelo_base": mlp.meta.get("motor"), "modelo_entrenado": mlp.meta.get("entrenado"),
             "fecha": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "fuente": "; ".join(fuente),
             "metodo": "por horizonte, el mejor modo (escala | umbral | recta | residual) según el CSI fuera de pliegue "
                       "(validación cruzada de 5 pliegues por sesión); Δsitio = a·Δmodelo·escala + b (+ ridge); umbral "
                       "F-beta; se adopta solo si suma más (anticipadas − falsas alarmas) fuera de pliegue; 20 % de "
                       "sesiones de prueba aparte",
             "modos": elegido, "csi_fuera_de_pliegue": tabla,
             "adoptada": bool(adoptada),
             "seleccion_por_crecida": {"sin_calibrar": cv["puntaje_sin"], "calibrado": cv["puntaje_con"]},
             "horizontes": final,
             "validacion": {"sin_calibrar": sin, "calibrado": con, "guion": {"sin_calibrar": g_sin, "calibrado": g_con}},
             "nota": "Sesiones simuladas con la física de la maqueta salvo las grabadas por el gateway: con la maqueta "
                     "física, recalibrar con sus sesiones (--bronze)."}
    if guardar:
        eco(f"  calibración guardada en {PF.guardar_calibracion(perfil.id, datos)}")
    return datos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--perfil", default="maqueta")
    ap.add_argument("--sesiones", type=int, default=400, help="sesiones simuladas")
    ap.add_argument("--bronze", help="carpeta con el Bronze del gateway del kit (sesiones reales de la maqueta)")
    ap.add_argument("--mezclar", action="store_true", help="con --bronze: suma también las sesiones simuladas")
    ap.add_argument("--semilla", type=int, default=7)
    a = ap.parse_args()
    calibrar(a.perfil, a.sesiones, a.bronze, a.mezclar, a.semilla)


if __name__ == "__main__":
    main()
