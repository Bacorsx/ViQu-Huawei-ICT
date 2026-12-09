"""Capa analítica: predicción de nivel y alerta roja a 15, 30, 60 y 120 min, con explicabilidad SHAP.

Horizontes en minutos (config.HORIZONTES_MIN): los fija la anticipación que dan los sensores (la subida en curso y el
paso de la crecida de N01 a N03, medido con herramientas/desfase.py), no un tiempo de concentración de 15–60 min: la
morfometría da ≈ 7 h para estas subcuencas (U14, H4). Más allá de 2 h el nivel depende de lluvia que aún no cae.

UN modelo por horizonte (XGBoost; sin él, HistGradientBoosting de scikit-learn): regresión del cambio de nivel
Δ = nivel(t+h) − nivel(t) (no del nivel absoluto: así SHAP no se queda solo con el rezago inmediato). Da el nivel
proyectado, su banda, la explicación y las métricas hidrológicas (NSE, KGE, PBIAS, MAE).

Alerta roja: el nivel proyectado supera un umbral que MAXIMIZA F-beta (config.MODELO_UMBRAL: F1 por defecto; F2 se evaluó
el 2026-11-19 y multiplica las falsas alarmas, ver herramientas/comparar_umbral.py) en pliegues
internos que solo ven datos de entrenamiento (validación anidada); la precisión y la detección reportadas son las de los
pliegues externos, que el umbral nunca vio. Hasta el 2026-11-11 el umbral se elegía para precisión ≥ 90 % con un margen;
esa regla resultó inestable entre pliegues y quedaba por debajo de F1 en precisión Y detección en todos los horizontes
(experimento en docs/DATOS_MODELO.md §1B). (Un clasificador aparte se probó y no mejoró: se quitó para simplificar.)

Umbral regional de lluvia: dos variables vienen del estudio de flujos de detritos de la Región de Coquimbo (Mardones,
2019; config.UMBRAL_REGIONAL): la lluvia del día anterior y la probabilidad de flujo con la lluvia del día y la del día
anterior. Se calculan con la lluvia que mide el propio nodo (no es información externa).

Validación cruzada por bloques de eventos (GroupKFold), no aleatoria (§15.7), siempre junto a la persistencia.

Entrenamiento con historiales: la historia incluye, además de las tormentas sintéticas, una tormenta real de CEAZA-Met
por evento regional del entorno del piloto, 2004–2026 (central/historico.py, simulacion/escenario.py); las métricas de
la alerta se separan por origen y, en las reales, por la representatividad de la estación (local ≤ 3 km, cercana
≤ 10 km, regional: config.HISTORICO; U17). Ninguna estación CEAZA es local: su lluvia es contexto, no la de la
quebrada. El nivel de esas tormentas sigue siendo simulado: validan el modelo frente al
simulador, no frente a la quebrada (DATOS_MODELO.md §1). En operación el modelo no recibe información externa: usa
solo lo que miden los nodos.
"""
from __future__ import annotations

import json
import math
import pickle
from itertools import product

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

import config as C
from central import validacion as V
from comun import almacen
from comun.isoterma import isoterma_m

try:
    import xgboost as xgb  # type: ignore
    MOTOR_ML = "xgboost"
except ImportError:
    from sklearn.ensemble import HistGradientBoostingRegressor
    MOTOR_ML = "sklearn-hgb"
try:
    import shap  # type: ignore
    MOTOR_SHAP = "shap.TreeExplainer"
except ImportError:
    shap = None
    MOTOR_SHAP = "shapley-exacto"

OBJETIVO_PRECISION = 0.90       # meta de precisión de la alerta roja (equipo; el informe pedía > 0,85): se informa en los
                                # criterios; el umbral ya no se elige con ella sino maximizando F1 (umbral_f1)
MARGEN_UMBRAL = 0.03            # solo para elegir_umbral (regla anterior, que se conserva para comparar)

FEATURES = ["nivel_cm", "nivel_lag15", "nivel_lag30", "nivel_lag60", "subida_15min_cm", "subida_30min_cm",
            "lluvia_15m_mm", "lluvia_30m_mm", "lluvia_1h_mm", "lluvia_3h_mm", "lluvia_6h_mm", "lluvia_24h_mm",
            "lluvia_72h_mm", "humedad_pct", "vib_nivel",
            "arriba_nivel_cm", "arriba_subida_15min_cm", "arriba_vib_nivel", "hora_sin", "hora_cos",
            "lluvia_ant1d_mm", "prob_flujo_regional"]
# jugadores para SHAP: variables relacionadas se explican juntas
JUGADORES = {"Nivel actual": ["nivel_cm"], "Nivel hace 15–60 min": ["nivel_lag15", "nivel_lag30", "nivel_lag60"],
             "Subida 15–30 min": ["subida_15min_cm", "subida_30min_cm"],
             "Lluvia 15 min–1 h": ["lluvia_15m_mm", "lluvia_30m_mm", "lluvia_1h_mm"],
             "Lluvia 3–6 h": ["lluvia_3h_mm", "lluvia_6h_mm"], "Lluvia antecedente (24 y 72 h)": ["lluvia_24h_mm", "lluvia_72h_mm"],
             "Humedad del suelo": ["humedad_pct"], "Vibración del suelo": ["vib_nivel"],
             "Sensor aguas arriba": ["arriba_nivel_cm", "arriba_subida_15min_cm", "arriba_vib_nivel"],
             "Hora del día": ["hora_sin", "hora_cos"],
             "Umbral regional de lluvia (día y día anterior)": ["lluvia_ant1d_mm", "prob_flujo_regional"]}


def nuevo_modelo():
    if MOTOR_ML == "xgboost":
        return xgb.XGBRegressor(n_estimators=400, learning_rate=0.05, max_depth=5, subsample=0.8,
                                colsample_bytree=0.9, min_child_weight=3, tree_method="hist", random_state=0)
    return HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, max_leaf_nodes=31,
                                         min_samples_leaf=20, l2_regularization=1.0, random_state=0)


def _aguas_arriba(nid: int):
    n = C.NODOS[nid]
    previos = [k for k, v in C.NODOS.items() if v.get("rol") == "sensor" and v.get("quebrada") == n.get("quebrada")
               and v.get("orden", 0) < n.get("orden", 0)]
    return max(previos, key=lambda k: C.NODOS[k]["orden"]) if previos else None


def preparar(serie: pd.DataFrame) -> pd.DataFrame:
    serie = serie.sort_values("ts")
    for c in ("vib_nivel", "humedad_pct"):
        if c not in serie:
            serie[c] = np.nan
    base = {int(nid): g.set_index("ts") for nid, g in serie.groupby("node_id")}
    partes = []
    for nid, g in base.items():
        g = g.copy()
        for m, k in ((15, 3), (30, 6), (60, 12)):
            g[f"nivel_lag{m}"] = g["nivel_cm"].shift(k)
        g["subida_30min_cm"] = g["nivel_cm"] - g["nivel_cm"].shift(6)
        ll = g["lluvia_mm"].fillna(0)
        g["lluvia_15m_mm"], g["lluvia_30m_mm"] = ll.rolling(3, min_periods=1).sum(), ll.rolling(6, min_periods=1).sum()
        for h_ in (24, 72):                                   # serie cada 5 min: 12 filas por hora
            g[f"lluvia_{h_}h_mm"] = ll.rolling(12 * h_, min_periods=1).sum()
        # umbral regional (Mardones, 2019): lluvia de las 24 h previas (≈ el día) y de las 24 h anteriores a esas
        g["lluvia_ant1d_mm"] = ll.rolling(288, min_periods=1).sum().shift(288).fillna(0)
        # isoterma: estimada con la temperatura del aire a la cota del nodo si la serie la trae (trama V2 o estación
        # vecina); si no, la de referencia (comun/isoterma.py)
        iso = None
        cota = C.NODOS.get(nid, {}).get("cota_m")
        if cota is not None and "temp_aire_c" in g and g["temp_aire_c"].notna().any():
            iso = isoterma_m(g["temp_aire_c"].to_numpy(), cota)
        g["prob_flujo_regional"] = C.prob_flujo_regional(g["lluvia_24h_mm"], g["lluvia_ant1d_mm"], iso)
        g["vib_nivel"] = g["vib_nivel"].fillna(0)
        arriba = _aguas_arriba(nid)
        if arriba is not None and arriba in base:            # lo que pasa en la cabecera llega después a la salida
            a = base[arriba].reindex(g.index)
            g["arriba_nivel_cm"], g["arriba_subida_15min_cm"] = a["nivel_cm"], a["subida_15min_cm"]
            g["arriba_vib_nivel"] = a["vib_nivel"].fillna(0)
        else:
            g["arriba_nivel_cm"] = g["arriba_subida_15min_cm"] = g["arriba_vib_nivel"] = np.nan
        hora = g.index.tz_convert("America/Santiago")
        h = hora.hour + hora.minute / 60
        g["hora_sin"], g["hora_cos"] = np.sin(2 * np.pi * h / 24), np.cos(2 * np.pi * h / 24)
        for m in C.HORIZONTES_MIN:
            g[f"obj_{m}min"] = g["nivel_cm"].shift(-(m // 5)) - g["nivel_cm"]
        partes.append(g.reset_index())
    df = pd.concat(partes, ignore_index=True)
    # bloques temporales separados por >24 h secas: cada crecida queda entera en un bloque
    humedo = (df.groupby("ts")["lluvia_6h_mm"].max() > 0) | (df.groupby("ts")["nivel_cm"].max() > 12)
    seco_largo = (~humedo).astype(int).groupby((humedo).cumsum()).cumsum() >= 288
    bloque = (seco_largo & ~seco_largo.shift(fill_value=False)).cumsum()
    df["bloque"] = df["ts"].map(bloque)
    df["evento"] = (df["nivel_cm"] > 12) | (df["lluvia_3h_mm"] > 0.5)
    return df


def metricas(y, yhat) -> dict:
    y, yhat = np.asarray(y), np.asarray(yhat)
    e = yhat - y
    sst = ((y - y.mean()) ** 2).sum()
    return {"MAE": float(np.abs(e).mean()), "RMSE": float(np.sqrt((e ** 2).mean())),
            "R2": float(1 - (e ** 2).sum() / sst) if sst > 0 else np.nan,
            "NSE": float(1 - (e ** 2).sum() / sst) if sst > 0 else np.nan,     # en regresión de nivel coincide con R²
            "PBIAS_pct": float(100 * e.sum() / y.sum()) if y.sum() else np.nan,
            "KGE": V.kge(y, yhat)}


# ---------------------------------------------------------------------------
# Umbral de probabilidad de la alerta roja
# ---------------------------------------------------------------------------
def elegir_umbral(real: np.ndarray, prob: np.ndarray, objetivo: float) -> float:
    """El menor umbral (máxima detección) con precisión ≥ objetivo; si ninguno llega, el de mayor precisión."""
    real, prob = np.asarray(real, bool), np.asarray(prob, float)
    if real.sum() == 0:
        return 0.5
    orden = np.argsort(-prob, kind="mergesort")
    p_ord, y_ord = prob[orden], real[orden]
    corte = np.r_[np.where(np.diff(p_ord))[0], len(p_ord) - 1]       # último índice de cada umbral distinto
    vp = np.cumsum(y_ord)[corte]
    precision = vp / (corte + 1)
    ok = np.flatnonzero((precision >= objetivo) & (vp >= 3))
    k = ok[-1] if len(ok) else int(np.argmax(np.where(vp >= 1, precision, -1)))
    return float(p_ord[corte[k]])


def umbral_fbeta(real: np.ndarray, prob: np.ndarray, beta: float = 1.0, min_vp: int = 3) -> float:
    """El umbral que maximiza F-beta = (1+β²)·VP / ((1+β²)·VP + β²·FN + FP), con al menos min_vp aciertos.
    β = 1 es F1; β = 2 pesa la detección el doble que la precisión. Sin positivos, 0,5."""
    real, prob = np.asarray(real, bool), np.asarray(prob, float)
    if real.sum() == 0:
        return 0.5
    orden = np.argsort(-prob, kind="mergesort")
    p_ord, y_ord = prob[orden], real[orden]
    corte = np.r_[np.where(np.diff(p_ord))[0], len(p_ord) - 1]       # último índice de cada umbral distinto
    vp = np.cumsum(y_ord)[corte]
    b2 = beta * beta
    f = (1 + b2) * vp / ((corte + 1) + b2 * real.sum())              # (1+β²)·VP / (alarmas + β²·positivos)
    f = np.where(vp >= min(min_vp, int(real.sum())), f, -1)
    return float(p_ord[corte[int(np.argmax(f))]])


def umbral_f1(real: np.ndarray, prob: np.ndarray, min_vp: int = 3) -> float:
    """F1 (β = 1): la regla del 2026-11-11, que se conserva para comparar."""
    return umbral_fbeta(real, prob, 1.0, min_vp)


def umbral_alerta(real: np.ndarray, prob: np.ndarray, min_vp: int = 3) -> float:
    """Regla vigente: F-beta con el beta de config.MODELO_UMBRAL (2 en la rama ViQu-Huawei)."""
    return umbral_fbeta(real, prob, C.MODELO_UMBRAL["beta"], min_vp)


def validar_anidado(X, y_delta, nivel, rojo, grupos, n_pliegues: int, objetivo: float | None = None) -> dict:
    """Validación anidada por eventos. En cada pliegue externo se entrena la regresión con los datos de entrenamiento;
    con pliegues internos (solo entrenamiento) se elige el umbral de nivel proyectado que maximiza F1, y se aplica al
    pliegue externo, que el umbral nunca vio. Con `objetivo`, usa la regla anterior (precisión ≥ objetivo + margen)."""
    n = len(X)
    delta, alarma, umbrales = np.full(n, np.nan), np.zeros(n, bool), []
    for tr, te in GroupKFold(n_splits=n_pliegues).split(X, rojo, grupos):
        Xtr, ytr, rtr, gtr = X.iloc[tr], y_delta.iloc[tr], rojo[tr], grupos.iloc[tr]
        interna = np.zeros(len(tr))
        for a, b in GroupKFold(n_splits=3).split(Xtr, rtr, gtr):
            reg = nuevo_modelo(); reg.fit(Xtr.iloc[a], ytr.iloc[a])
            interna[b] = nivel.iloc[tr].iloc[b] + reg.predict(Xtr.iloc[b])
        u = umbral_alerta(rtr, interna) if objetivo is None else elegir_umbral(rtr, interna, objetivo + MARGEN_UMBRAL)
        reg = nuevo_modelo(); reg.fit(Xtr, ytr)
        delta[te] = reg.predict(X.iloc[te])
        alarma[te] = nivel.iloc[te].to_numpy() + delta[te] >= u
        umbrales.append(u)
    return {"nivel_proyectado": nivel.to_numpy() + delta, "alarma": alarma, "umbrales": umbrales}


def _historicas() -> list[dict]:
    try:
        h = json.loads((C.DATOS / "escenarios" / "historicas.json").read_text(encoding="utf-8"))
        return h if isinstance(h, list) else []
    except (OSError, ValueError):
        return []


def _limite_historicas():
    """Inicio de las tormentas reales en la historia (None si no hay): para separar sus métricas."""
    try:
        h = _historicas()
        return pd.Timestamp(h[0]["inicio"]) if h else None
    except (IndexError, KeyError, ValueError):
        return None


def bandas_historicas(ts: pd.Series, historicas: list[dict] | None = None) -> np.ndarray:
    """Banda de representatividad de la lluvia (local / cercana / regional / desconocida, config.HISTORICO) de cada
    instante que cae en una tormenta real o en las horas que le siguen hasta la próxima; "" fuera de ellas (U17)."""
    h = _historicas() if historicas is None else historicas
    out = np.full(len(ts), "", dtype=object)
    t = pd.Series(pd.to_datetime(pd.Series(ts).to_numpy(), utc=True))
    tramos = sorted((pd.Timestamp(x["inicio"]).tz_convert("UTC") if pd.Timestamp(x["inicio"]).tzinfo
                     else pd.Timestamp(x["inicio"], tz="UTC"), x.get("representatividad") or "desconocida")
                    for x in h if x.get("inicio"))
    for i, (ini, banda) in enumerate(tramos):
        m = (t >= ini).to_numpy().copy()
        if i + 1 < len(tramos):
            m &= (t < tramos[i + 1][0]).to_numpy()
        out[m] = banda
    return out


# ---------------------------------------------------------------------------
# SHAP
# ---------------------------------------------------------------------------
def _shapley_exacto(modelo, x: pd.DataFrame, fondo: pd.DataFrame) -> dict:
    nombres = list(JUGADORES)
    M = len(nombres)
    mascaras = np.array(list(product([0, 1], repeat=M)), dtype=bool)          # 2^M coaliciones
    B = len(fondo)
    X = np.repeat(fondo[FEATURES].to_numpy()[None, :, :], len(mascaras), axis=0)
    xv = x[FEATURES].to_numpy().ravel()
    for j, nom in enumerate(nombres):
        for c in [FEATURES.index(c) for c in JUGADORES[nom]]:
            X[mascaras[:, j], :, c] = xv[c]
    v = modelo.predict(pd.DataFrame(X.reshape(-1, len(FEATURES)), columns=FEATURES)).reshape(len(mascaras), B).mean(1)
    idx = {tuple(m): i for i, m in enumerate(mascaras)}
    tam = mascaras.sum(1)
    peso = np.array([math.factorial(s) * math.factorial(M - s - 1) / math.factorial(M) for s in range(M)])
    phi = np.zeros(M)
    for j in range(M):
        sin_j = np.where(~mascaras[:, j])[0]
        con_j = [idx[tuple(np.where(np.arange(M) == j, True, mascaras[i]))] for i in sin_j]
        phi[j] = (peso[tam[sin_j]] * (v[con_j] - v[sin_j])).sum()
    return {"base": float(v[0]), "phi": dict(zip(nombres, phi))}


def explicar(modelo, x: pd.DataFrame, fondo: pd.DataFrame) -> dict:
    if shap is not None:
        ex = shap.TreeExplainer(modelo, fondo[FEATURES], feature_perturbation="interventional")
        vals = ex.shap_values(x[FEATURES])[0]
        phi = {n: float(sum(vals[FEATURES.index(c)] for c in cols)) for n, cols in JUGADORES.items()}
        return {"base": float(np.ravel(ex.expected_value)[0]), "phi": phi}
    return _shapley_exacto(modelo, x, fondo)


def texto_explicacion(nivel_actual, nivel_pred, minutos, phi: dict) -> str:
    tot = sum(abs(v) for v in phi.values()) or 1
    top = sorted(phi.items(), key=lambda kv: -abs(kv[1]))[:3]
    partes = [f"en un {100 * abs(v) / tot:.0f} % a {n.lower()} ({'+' if v >= 0 else '−'}{abs(v):.1f} cm)" for n, v in top]
    return (f"El nivel proyectado a {minutos} min de {nivel_pred:.0f} cm (actual {nivel_actual:.0f} cm) responde "
            + ", ".join(partes[:-1]) + " y " + partes[-1] + ".")


_PREPARADA: dict = {}


VENTANA_VIVO = pd.Timedelta(days=3)     # lo que necesitan las variables más largas (lluvia de 72 h)


def _serie_preparada(desde=None) -> pd.DataFrame:
    """Gold preparada para predecir, en caché mientras Gold no cambie (el panel pide muchos instantes seguidos).
    Con `desde` (modo en vivo) solo se prepara la ventana que necesitan las variables."""
    filtro, params = ("WHERE ts >= ?", [desde - VENTANA_VIVO]) if desde is not None else ("", [])
    n = almacen.consultar(f"SELECT COUNT(*) AS n, MAX(ts) AS u FROM gold_serie_5min {filtro}", params).iloc[0].tolist()
    clave = (str(desde), *map(str, n))
    if _PREPARADA.get("n") != clave:
        _PREPARADA.update(n=clave, df=preparar(almacen.consultar(f"SELECT * FROM gold_serie_5min {filtro}", params)))
    return _PREPARADA["df"]


def predecir_en(node_id: int, ts=None, desde=None) -> list[dict]:
    """Predicción, pre-alerta roja y explicación para un sensor en un instante (por defecto, el último)."""
    df = _serie_preparada(desde)
    df = df[df["node_id"] == int(node_id)].dropna(subset=["nivel_cm", "nivel_lag60"])
    if ts is not None:
        t = pd.Timestamp(ts)
        t = t.tz_localize("UTC") if t.tzinfo is None else t
        df = df[df["ts"] <= t]
    if df.empty:
        return []
    fila = df.iloc[[-1]]
    fondo = df.sample(min(32, len(df)), random_state=1)
    meta = json.loads((C.MODELOS / "metricas.json").read_text())
    salida = []
    for m in C.HORIZONTES_MIN:
        with open(C.MODELOS / f"modelo_{m}min.pkl", "rb") as f:
            reg = pickle.load(f)
        nivel = float(fila["nivel_cm"].iloc[0])
        pred = max(nivel + float(reg.predict(fila[FEATURES])[0]), 0)
        info = meta["metricas"][f"{m}min"]
        lo, hi = info["banda_90"]
        e = explicar(reg, fila, fondo)
        salida.append({"node_id": int(node_id), "ts": fila["ts"].iloc[0].isoformat(), "horizonte_min": m,
                       "nivel_actual_cm": nivel, "nivel_pred_cm": pred, "banda_inf_cm": max(pred + lo, 0),
                       "banda_sup_cm": pred + hi, "umbral_alerta_cm": info["umbral_alerta"],
                       "alerta_roja": bool(pred >= info["umbral_alerta"]),
                       "shap_base": e["base"], "shap": e["phi"], "explicacion": texto_explicacion(nivel, pred, m, e["phi"])})
    return salida


# ---------------------------------------------------------------------------
def entrenar_y_predecir(n_pliegues: int = 5, verbose: bool = True, forzar: bool = False, registrar: bool = True) -> dict:
    """Entrena una versión nueva en datos/modelos/_entrenando/ y la pasa por el registro auditable
    (central/registro_modelos.py): queda vigente solo si no empeora frente a la actual, o si `forzar`.
    registrar=False: entrena sin archivar ni tocar lo vigente (para reproducir una versión)."""
    import shutil
    from central import registro_modelos as RM
    staging = C.MODELOS / "_entrenando"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    serie = almacen.consultar("SELECT * FROM gold_serie_5min")
    from simulacion.control import fin_historia          # solo la historia: las corridas en vivo no entrenan
    fin = fin_historia()
    if fin is not None:
        serie = serie[pd.to_datetime(serie["ts"], utc=True) <= (fin.tz_convert("UTC") if fin.tzinfo else fin.tz_localize("UTC"))]
    df = preparar(serie)
    resultados, hist, ultimas, global_imp = {}, [], [], []
    rojo_cm = C.ALERTA["rojo"]["nivel_cm"]
    for m in C.HORIZONTES_MIN:
        obj, clave = f"obj_{m}min", f"{m}min"
        d = df.dropna(subset=["nivel_cm", "nivel_lag60", obj])
        d = d[~d["sin_datos"].astype(bool)].reset_index(drop=True)
        X, y, grupos = d[FEATURES], d[obj], d["bloque"]
        real = d["nivel_cm"] + y
        pers = d["nivel_cm"]
        rojo = (real >= rojo_cm).to_numpy()
        v = validar_anidado(X, y, d["nivel_cm"], rojo, grupos, n_pliegues)
        pred, alarma = pd.Series(v["nivel_proyectado"], index=d.index), v["alarma"]
        ev = d["evento"].to_numpy()
        res_ev = (real - pred)[ev]
        r = resultados[clave] = {
            "modelo_todo": metricas(real, pred), "persistencia_todo": metricas(real, pers),
            "modelo_eventos": metricas(real[ev], pred[ev]), "persistencia_eventos": metricas(real[ev], pers[ev]),
            "n": int(len(d)), "n_eventos": int(ev.sum()), "bloques": int(grupos.nunique()),
            "banda_90": [float(np.quantile(res_ev, 0.05)), float(np.quantile(res_ev, 0.95))],
            "umbrales_pliegues_cm": [round(u, 2) for u in v["umbrales"]],
        }
        r["alerta_rojo"] = {"modelo": V.metricas_clasificacion(rojo, pred, alarma),
                            "regresion_sin_ajuste": V.metricas_alerta(real, pred, rojo_cm),
                            "persistencia": V.metricas_alerta(real, pers, rojo_cm)}
        lim = _limite_historicas()
        if lim is not None:                              # mismas alarmas, separadas por el origen de la tormenta
            hist_m = (d["ts"] >= lim).to_numpy()
            r["alerta_por_origen"] = {o: V.metricas_clasificacion(rojo[m_], pred.to_numpy()[m_], alarma[m_])
                                      for o, m_ in (("sinteticas", ~hist_m), ("historicas_ceaza", hist_m))}
            # las reales, por representatividad de la estación (U17): la lluvia lejana subestima el pico
            banda = bandas_historicas(d["ts"])
            for b in ("local", "cercana", "regional", "desconocida"):
                m_ = hist_m & (banda == b)
                if m_.any():
                    r["alerta_por_origen"][f"historicas_ceaza_{b}"] = V.metricas_clasificacion(
                        rojo[m_], pred.to_numpy()[m_], alarma[m_])
        r["criterios"] = V.evaluar_criterios(r["modelo_eventos"], r["alerta_rojo"]["modelo"])
        hist.append(pd.DataFrame({"ts": d["ts"].to_numpy(), "node_id": d["node_id"].to_numpy(), "horizonte_min": m,
                                  "nivel_real_cm": real.to_numpy(), "nivel_pred_cm": pred.to_numpy(), "alerta_roja": alarma}))

        # modelo final con todos los datos; el umbral final se elige con el nivel proyectado fuera de pliegue
        final = nuevo_modelo(); final.fit(X, y)
        r["umbral_alerta"] = umbral_alerta(rojo, pred.to_numpy())
        with open(staging / f"modelo_{m}min.pkl", "wb") as f:
            pickle.dump(final, f)
        fondo = d.sample(32, random_state=1)

        # importancia global: media de |SHAP| sobre instantes de crecida
        muestra = d[d["evento"]].sample(min(30, int(d["evento"].sum())), random_state=2)
        phis = [explicar(final, muestra.iloc[[i]], fondo)["phi"] for i in range(len(muestra))]
        imp = pd.DataFrame(phis).abs().mean()
        global_imp.append(pd.DataFrame({"horizonte_min": m, "variable": imp.index, "shap_abs_medio": imp.values}))

        # explicación local del último instante de cada sensor (lo que ve el operador)
        for nid, g in d.groupby("node_id"):
            ult = g.iloc[[-1]]
            delta = float(final.predict(ult[FEATURES])[0])
            e = explicar(final, ult, fondo)
            nivel = float(ult["nivel_cm"].iloc[0])
            lo, hi = r["banda_90"]
            ultimas.append({"node_id": nid, "ts": ult["ts"].iloc[0], "horizonte_min": m, "nivel_actual_cm": nivel,
                            "nivel_pred_cm": max(nivel + delta, 0), "banda_inf_cm": max(nivel + delta + lo, 0),
                            "banda_sup_cm": nivel + delta + hi,
                            "alerta_roja": bool(max(nivel + delta, 0) >= r["umbral_alerta"]),
                            "shap_base": e["base"], "shap_json": json.dumps(e["phi"], ensure_ascii=False),
                            "explicacion": texto_explicacion(nivel, max(nivel + delta, 0), m, e["phi"])})
        if verbose:
            a, ap = r["alerta_rojo"]["modelo"], r["alerta_rojo"]["persistencia"]
            print(f"  {m:>3} min | eventos: MAE {r['modelo_eventos']['MAE']:.2f} cm (persistencia {r['persistencia_eventos']['MAE']:.2f}), "
                  f"NSE {r['modelo_eventos']['NSE']:.3f} (persistencia {r['persistencia_eventos']['NSE']:.3f}), KGE {r['modelo_eventos']['KGE']:.3f}")
            print(f"          alerta roja (umbral {r['umbral_alerta']:.1f} cm): precisión {a['precision']:.1%}, detección {a['deteccion_POD']:.1%}, "
                  f"PR-AUC {a['pr_auc']:.3f} · {a['eventos']} instantes ({100 * a['tasa_base']:.2f} %) · "
                  f"persistencia: precisión {ap['precision']:.1%}, detección {ap['deteccion_POD']:.1%}")
            for o, x in r.get("alerta_por_origen", {}).items():
                print(f"          · {o}: precisión {x['precision']:.1%}, detección {x['deteccion_POD']:.1%} ({x['eventos']} instantes)")
            no = [k for k, c in r["criterios"].items() if c["cumple"] is False]
            print(f"          criterios: {'todos cumplen' if not no else 'no cumplen ' + ', '.join(no)}")

    tablas = {"gold_predicciones": pd.DataFrame(ultimas), "gold_predicciones_hist": pd.concat(hist, ignore_index=True),
              "gold_shap_global": pd.concat(global_imp, ignore_index=True)}
    meta = {"motor_ml": MOTOR_ML, "motor_shap": MOTOR_SHAP, "features": FEATURES, "horizontes_min": list(C.HORIZONTES_MIN),
            "validacion": f"GroupKFold({n_pliegues}) por bloques de eventos; umbral de la alerta que maximiza "
                          f"F-beta (beta = {C.MODELO_UMBRAL['beta']}) en pliegues internos (anidada)",
            "umbral_regional": {k: v for k, v in C.UMBRAL_REGIONAL.items()},
            "objetivo_precision": OBJETIVO_PRECISION, "metricas": resultados,
            "entrenado": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "huella_datos": huella_datos(),
            "nota": "Nivel simulado: tormentas sintéticas + hietogramas reales de CEAZA-Met (2004–2026). "
                    "No son resultados de terreno: el ML se valida con historiales y el terreno valida enlace, energía y Kalman.",
            "experimental": C.MODELO_EXPERIMENTAL}
    (staging / "metricas.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False, default=float))
    tablas["gold_validacion_alertas"] = pd.DataFrame(
        [{"horizonte": k, "referencia": ref, **{x: y for x, y in a.items() if x != "matriz"}, **a["matriz"]}
         for k, v in resultados.items() for ref, a in v["alerta_rojo"].items()])
    tablas["gold_metricas_modelo"] = pd.DataFrame(
        [{"horizonte": k, "subconjunto": s, "referencia": ref, **v[f"{ref}_{s}"]}
         for k, v in resultados.items() for s in ("todo", "eventos") for ref in ("modelo", "persistencia")])
    meta["huella_predicciones"] = RM.huella_predicciones(tablas["gold_predicciones_hist"])
    if registrar:
        meta["version"] = RM.registrar_entrenamiento(staging, meta, tablas, forzar=forzar)
        if verbose:
            v = meta["version"]
            print(f"  versión {v['id']}: " + ("VIGENTE" if v["promovida"] else "CANDIDATA (no reemplaza a la vigente)")
                  + (f" · empeora: {'; '.join(v['regresiones'])}" if v["regresiones"] else ""))
    shutil.rmtree(staging, ignore_errors=True)
    return meta


def reproducir(version: str) -> dict:
    """Vuelve a entrenar sin registrar y compara con la versión archivada: mismas predicciones fuera de pliegue, mismos
    datos y misma configuración = reproducible. Queda en la bitácora del registro."""
    from central import registro_modelos as RM
    man = json.loads((C.MODELOS / "versiones" / version / "manifiesto.json").read_text(encoding="utf-8"))
    meta = entrenar_y_predecir(verbose=False, registrar=False)
    r = {"version": version, "mismos_datos": meta["huella_datos"] == man["huella_datos"],
         "misma_config": RM.huella_config() == man["huella_config"],
         "mismas_predicciones": meta["huella_predicciones"] == man.get("huella_predicciones")}
    r["reproducible"] = all(r[k] for k in ("mismos_datos", "misma_config", "mismas_predicciones"))
    RM._bitacora("reproduccion", **r)
    return r


# ----------------------------------------------------------------------------- ¿hay que reentrenar?
# El modelo se entrena UNA vez (viene entrenado en paquete/, lanzador/instalar.py) y solo se vuelve a entrenar si llega
# información nueva: lluvia, caudal o eventos documentados cargados en el esquema historico (herramientas/descarga_*,
# central/historico.py). La «huella» resume esas tablas; se guarda en metricas.json al entrenar.
HUELLA_TABLAS = {"lluvia_horaria": "ts AT TIME ZONE 'UTC'", "lluvia_diaria": "dia",
                 "caudal_horario": "ts AT TIME ZONE 'UTC'", "evento": "fecha", "estacion_excluida": None}


def huella_datos() -> dict:
    """Filas y último instante de cada tabla de información histórica que alimenta la historia de entrenamiento."""
    out = {}
    for tabla, col in HUELLA_TABLAS.items():
        try:
            sql = f"SELECT COUNT(*) AS n{f', (MAX({col}))::text AS ultimo' if col else ''} FROM historico.{tabla}"
            r = almacen.consultar(sql).iloc[0]
            out[tabla] = {"filas": int(r["n"]), **({"ultimo": r["ultimo"]} if col else {})}
        except Exception:                                    # noqa: BLE001 — tabla aún no creada
            out[tabla] = {"filas": 0}
    return out


def estado_modelo() -> dict:
    """{'entrenado', 'al_dia', 'cambios'}: al_dia=False si la información histórica cambió desde el último entrenamiento."""
    try:
        meta = json.loads((C.MODELOS / "metricas.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"entrenado": False, "al_dia": False, "cambios": ["no hay modelo entrenado"]}
    faltan = [m for m in C.HORIZONTES_MIN if not (C.MODELOS / f"modelo_{m}min.pkl").exists()]
    if faltan:
        return {"entrenado": False, "al_dia": False, "cambios": [f"falta el modelo de {m} min" for m in faltan]}
    antes = meta.get("huella_datos")
    if antes is None:                                        # entrenado antes de que existiera la huella: se acepta
        return {"entrenado": True, "al_dia": True, "cambios": []}
    ahora = huella_datos()
    cambios = [f"historico.{t}: {antes.get(t, {}).get('filas', 0)} → {ahora[t]['filas']} filas"
               for t in ahora if ahora[t] != antes.get(t, {"filas": 0})]
    return {"entrenado": True, "al_dia": not cambios, "cambios": cambios}


def predicciones_vigentes(desde=None) -> dict:
    """Modo en vivo: predicción del último instante de cada sensor con los modelos ya entrenados (sin reentrenar)."""
    if not (C.MODELOS / "metricas.json").exists():
        return {"predicciones": 0, "aviso": "sin modelos entrenados (correr central.pipeline historia)"}
    filas = []
    for nid, cfg in C.NODOS.items():
        if cfg["rol"] != "sensor":
            continue
        for x in predecir_en(nid, desde=desde):
            filas.append({k: x[k] for k in ("node_id", "horizonte_min", "nivel_actual_cm", "nivel_pred_cm", "banda_inf_cm",
                                            "banda_sup_cm", "alerta_roja", "explicacion")}
                         | {"ts": pd.Timestamp(x["ts"]), "shap_json": json.dumps(x["shap"], ensure_ascii=False)})
    if filas:
        almacen.escribir("gold_predicciones", pd.DataFrame(filas))
    return {"predicciones": len(filas)}
