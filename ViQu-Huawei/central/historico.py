"""Análisis histórico de la lluvia, hecho por el programa (fuera de línea).

  python -m central.historico          # analiza el esquema historico y guarda las tablas gold_hist_*

Lee la lluvia de CEAZA-Met que pasó el control de calidad (vistas historico.lluvia_*_valida) y los eventos
documentados (historico.evento), y calcula:

  1. Tormentas por estación: lluvia separada por ≥ seco_h horas secas, con total ≥ min_mm; duración, total e
     intensidades máximas en 1, 3 y 24 h.
  2. Eventos regionales: tormentas de distintas estaciones que se traslapan en el tiempo son el mismo sistema.
  3. Frecuencia (informe §6.2, Gumbel por máxima verosimilitud) del máximo diario anual de cada estación con años
     completos, con los valores de retorno de 10, 25 y 50 años; y tendencia (§6.6, Mann-Kendall con pendiente de Sen)
     del máximo diario y del total anual.
  4. Período de retorno de cada tormenta: su lluvia máxima en 24 h móviles, dividida por el factor de Hershfield
     (1,13) para llevarla a día calendario, frente al Gumbel de su estación.
  5. Umbral de lluvia y eventos documentados (§10.2): para cada umbral intensidad-duración publicado, la envolvente de
     los eventos documentados, el umbral REGIONAL de Mardones (2019) y la regla de disparo del simulador, cuántos
     eventos regionales (del entorno del piloto y de toda la región) lo superaron con y sin
     un aluvión documentado (detección y falsas alarmas).
  6. Lluvia real para la historia de entrenamiento: por cada evento regional, la secuencia completa (todas sus
     tormentas, con las pausas entre ellas) de la estación más cercana al piloto. Un temporal de varios días tiene a
     menudo lo más intenso al final: tomar solo la primera tormenta lo pierde (julio de 2026).
  7. ¿Reproduce el simulador los eventos documentados? (simulacion_vs_documentados): con la historia ya simulada,
     cuántos eventos documentados tuvieron un aluvión simulado y cuántos aluviones simulados no tienen registro.
  8. Crecidas con caudal real de la DGA (si se cargó con herramientas/descarga_dga.py): para cada evento regional y
     estación fluviométrica, la lluvia de las estaciones CEAZA cercanas frente al caudal medido: caudal base y máximo,
     retardo de la punta, constante de recesión, coeficiente de escorrentía (si se conoce el área) y el ajuste del
     reservorio lineal (la misma estructura del simulador, simulacion/hidrologia.py) con su NSE y KGE (§6.3, §10.1).

Reglas del diagnóstico del especialista que respeta:
  * Separar dominios: esto entrena, calibra y da contexto; la alerta en operación no lo usa.
  * Sin validación circular: las etiquetas son eventos documentados (con fuente), nunca salidas del simulador. El
    catálogo de eventos está incompleto: una «falsa alarma» puede ser un evento que nadie registró. Por eso el umbral
    empírico se marca como preliminar mientras haya menos de MIN_EVENTOS_UMBRAL eventos documentados.
"""
from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pandas as pd
from scipy import signal, stats

import config as C
from central.gold import mann_kendall
from comun import almacen as A

P = C.HISTORICO
MIN_EVENTOS_UMBRAL = 5
T_MAX = 1000.0                       # tope del período de retorno informado (fuera de la serie no tiene sentido más)
HERSHFIELD = 1.13                    # máximo en 24 h móviles ≈ 1,13 × máximo en un día calendario (Hershfield, 1961; OMM)
UMBRAL_MARDONES = "Mardones (2019), umbral regional"
UMBRAL_SIMULADOR = "Regla del simulador (mm en 1 h)"


# ---------------------------------------------------------------------------------------------------- geografía
def piloto() -> tuple[float, float]:
    """Centro de los sensores del piloto (lat, lon)."""
    s = [v for v in C.NODOS_BASE.values() if v["rol"] == "sensor"]
    return float(np.mean([v["lat"] for v in s])), float(np.mean([v["lon"] for v in s]))


def km(lat, lon, lat0: float, lon0: float):
    """Distancia aproximada en km (equirectangular; error despreciable a escala regional)."""
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    return 6371.0 * np.hypot(np.radians(lon - lon0) * np.cos(np.radians(lat0)), np.radians(lat - lat0))


# ---------------------------------------------------------------------------------------------------- 1. tormentas
def tormentas(horaria: pd.DataFrame, seco_h: float | None = None, min_mm: float | None = None) -> pd.DataFrame:
    """horaria: codigo, ts (inicio de la hora), mm. Una fila por tormenta con total ≥ min_mm."""
    seco_h = P["seco_h"] if seco_h is None else seco_h
    min_mm = P["min_mm"] if min_mm is None else min_mm
    cols = ["codigo", "inicio", "fin", "horas", "total_mm", "i1h_mm", "i3h_mm", "i24h_mm", "i_media_mm_h"]
    filas = []
    h = horaria[horaria["mm"] > 0].sort_values(["codigo", "ts"])
    for cod, g in h.groupby("codigo", sort=False):
        nueva = (g["ts"].diff() > pd.Timedelta(hours=seco_h)).cumsum()
        for _, s in g.groupby(nueva):
            total = float(s["mm"].sum())
            if total < min_mm:
                continue
            serie = s.set_index("ts")["mm"].resample("1h").sum()          # continua: las horas secas cuentan 0
            n = len(serie)
            filas.append((cod, serie.index[0], serie.index[-1] + pd.Timedelta(hours=1), n, total, float(serie.max()),
                          float(serie.rolling(3, min_periods=1).sum().max()),
                          float(serie.rolling(24, min_periods=1).sum().max()), total / n))
    return pd.DataFrame(filas, columns=cols)


# ---------------------------------------------------------------------------------------------------- 2. eventos regionales
def eventos_regionales(t: pd.DataFrame, seco_h: float | None = None) -> pd.Series:
    """Id (fecha de inicio AAAA-MM-DD) del sistema al que pertenece cada tormenta: las que se traslapan en el tiempo,
    con una tolerancia de seco_h horas, son el mismo evento regional."""
    seco = pd.Timedelta(hours=P["seco_h"] if seco_h is None else seco_h)
    ids, usados, fin, actual = {}, set(), None, None
    for i, r in t.sort_values("inicio").iterrows():
        if fin is None or r["inicio"] > fin + seco:
            actual = r["inicio"].strftime("%Y-%m-%d")
            k = 2
            while actual in usados:
                actual = f"{r['inicio']:%Y-%m-%d}·{k}"
                k += 1
            usados.add(actual)
            fin = r["fin"]
        else:
            fin = max(fin, r["fin"])
        ids[i] = actual
    return pd.Series(ids, dtype="object").reindex(t.index)


# ---------------------------------------------------------------------------------------------------- 3. frecuencia
def maximos_anuales(diaria: pd.DataFrame, mensual: pd.DataFrame, meses_min: int | None = None) -> pd.DataFrame:
    """Máximo diario y total de cada año COMPLETO (≥ meses_min meses con dato) por estación.

    La serie diaria solo se descargó para los meses con ≥ 5 mm: en un año sin ninguno, el máximo diario es a lo más el
    mayor total mensual, y se usa ese valor (cota superior, pequeña)."""
    meses_min = P["meses_min_anio"] if meses_min is None else meses_min
    m = mensual.assign(anio=pd.to_datetime(mensual["mes"]).dt.year)
    anual = m.groupby(["codigo", "anio"]).agg(meses=("mm", "size"), total_mm=("mm", "sum"), max_mes=("mm", "max"))
    anual = anual[anual["meses"] >= meses_min]
    d = diaria.assign(anio=pd.to_datetime(diaria["dia"]).dt.year)
    maxd = d.groupby(["codigo", "anio"])["mm"].max().rename("max_dia")
    anual = anual.join(maxd, how="left")
    anual["max_mm"] = anual["max_dia"].fillna(anual["max_mes"])
    return anual.reset_index()[["codigo", "anio", "meses", "max_mm", "total_mm"]]


def gumbel(x) -> dict:
    """Ajuste de Gumbel (máxima verosimilitud, scipy.stats.gumbel_r) y valores de retorno de referencia."""
    x = np.asarray(x, float)
    mu, beta = stats.gumbel_r.fit(x)
    ks = stats.kstest(x, "gumbel_r", args=(mu, beta)).pvalue
    return {"mu": float(mu), "beta": float(beta), "ks_p": float(ks),
            **{f"p{T}_mm": float(stats.gumbel_r.ppf(1 - 1 / T, mu, beta)) for T in P["retornos"]}}


def periodo_retorno(x, mu: float, beta: float):
    """Años de período de retorno de una lluvia x según el Gumbel (mu, beta); tope T_MAX."""
    p = stats.gumbel_r.cdf(np.asarray(x, float), mu, beta)
    return np.clip(1.0 / np.clip(1.0 - p, 1.0 / T_MAX, None), 1.0, T_MAX)


def frecuencia(maximos: pd.DataFrame, anios_min: int | None = None) -> pd.DataFrame:
    anios_min = P["anios_min_gumbel"] if anios_min is None else anios_min
    filas = []
    for cod, g in maximos.sort_values("anio").groupby("codigo"):
        if len(g) < anios_min:
            continue
        gb = gumbel(g["max_mm"])
        mk_max = mann_kendall(g["max_mm"].to_numpy(), por_unidad=1.0)
        mk_tot = mann_kendall(g["total_mm"].to_numpy(), por_unidad=1.0)
        i = int(g["max_mm"].to_numpy().argmax())
        filas.append({"codigo": cod, "anios": len(g), "desde": int(g["anio"].min()), "hasta": int(g["anio"].max()), **gb,
                      "max_mm": float(g["max_mm"].max()), "anio_max": int(g["anio"].iloc[i]),
                      "T_max_anios": float(periodo_retorno(g["max_mm"].max(), gb["mu"], gb["beta"])),
                      "tendencia_max": mk_max["tendencia"], "p_max": mk_max["p"], "sen_max_mm_anio": mk_max["pendiente"],
                      "tendencia_total": mk_tot["tendencia"], "p_total": mk_tot["p"],
                      "sen_total_mm_anio": mk_tot["pendiente"]})
    return pd.DataFrame(filas)


# ---------------------------------------------------------------------------------------------------- 5. umbrales
def etiquetar(t: pd.DataFrame, est: pd.DataFrame, eventos: pd.DataFrame, radio_km: float | None = None) -> pd.Series:
    """Para cada tormenta, los ids de eventos documentados a ≤ radio_km de su estación con fecha entre el día antes
    del inicio y el día después del fin ('' si ninguno)."""
    radio_km = P["radio_evento_km"] if radio_km is None else radio_km
    pos = est.set_index("codigo")[["lat", "lon"]]
    out = pd.Series("", index=t.index, dtype="object")
    if t.empty:
        return out
    dia = pd.Timedelta(days=1)
    desde, hasta = (t["inicio"] - dia).dt.tz_localize(None).dt.normalize(), (t["fin"] + dia).dt.tz_localize(None).dt.normalize()
    for _, e in eventos.iterrows():
        f = pd.Timestamp(e["fecha"])
        cerca = km(pos["lat"], pos["lon"], e["lat"], e["lon"]) <= radio_km
        cods = set(pos.index[cerca])
        m = t["codigo"].isin(cods) & (desde <= f) & (hasta >= f)
        out[m] = out[m].map(lambda s, i=e["id"]: f"{s},{i}".strip(","))
    return out


def supera(t: pd.DataFrame, a: float, b: float) -> pd.Series:
    """La tormenta supera el umbral intensidad-duración I = a·D^b (intensidad media sobre toda su duración)."""
    return t["i_media_mm_h"] >= a * t["horas"].astype(float) ** b


def evaluar_umbral(ev: pd.DataFrame, columna: str) -> dict:
    """Tabla de contingencia por evento regional: ev tiene 'con_evento' (bool) y la columna booleana del umbral."""
    s, e = ev[columna].astype(bool), ev["con_evento"].astype(bool)
    tp, fn, fp, tn = int((s & e).sum()), int((~s & e).sum()), int((s & ~e).sum()), int((~s & ~e).sum())
    return {"aciertos": tp, "omisiones": fn, "falsas_alarmas": fp, "correctos_negativos": tn,
            "deteccion": tp / (tp + fn) if tp + fn else np.nan,
            "razon_falsas_alarmas": fp / (tp + fp) if tp + fp else np.nan}


def prob_regional(t: pd.DataFrame, diaria: pd.DataFrame) -> pd.Series:
    """Para cada tormenta, la mayor probabilidad de flujo del umbral regional de Mardones (2019) en los días que dura:
    lluvia del día y del día anterior de su estación (lluvia diaria de CEAZA-Met, día en hora de Chile), con la isoterma
    de referencia (config.UMBRAL_REGIONAL). Un día sin registro diario cuenta 0 mm."""
    if t.empty:
        return pd.Series(dtype=float)
    dd = diaria.assign(dia=pd.to_datetime(diaria["dia"]).dt.date)
    mm = {(c, d): float(v) for c, d, v in zip(dd["codigo"], dd["dia"], dd["mm"])}
    un_dia = pd.Timedelta(days=1)
    out = []
    for r in t.itertuples():
        ini = pd.Timestamp(r.inicio).tz_convert("America/Santiago").date()
        fin = (pd.Timestamp(r.fin) - pd.Timedelta(minutes=1)).tz_convert("America/Santiago").date()
        dias = pd.date_range(ini, fin, freq="D").date
        pd_ = np.array([mm.get((r.codigo, x), 0.0) for x in dias])
        pa_ = np.array([mm.get((r.codigo, (pd.Timestamp(x) - un_dia).date()), 0.0) for x in dias])
        out.append(float(np.max(C.prob_flujo_regional(pd_, pa_))) if len(dias) else 0.0)
    return pd.Series(out, index=t.index)


def lluvia_dia_regional(p: float, lluvia_dia_anterior_mm: float = 0.0) -> float:
    """Lluvia del día que lleva la probabilidad regional a p (con la isoterma de referencia)."""
    u = C.UMBRAL_REGIONAL
    z = np.log(p / (1 - p))
    return float((z - u["constante"] - u["b_isoterma"] * u["isoterma_ref_m"]
                  - u["b_lluvia_dia_anterior"] * lluvia_dia_anterior_mm) / u["b_lluvia_dia"])


def envolvente(t: pd.DataFrame, b: float) -> float | None:
    """Umbral empírico I = a·D^b que pasa por la tormenta documentada más débil (con el exponente b de Caine)."""
    pos = t[t["evento_doc"] != ""]
    if pos.empty:
        return None
    return float((pos["i_media_mm_h"] / pos["horas"].astype(float) ** b).min())


# ---------------------------------------------------------------------------------------------------- 6. entrenamiento
def para_entrenamiento(t: pd.DataFrame, horaria: pd.DataFrame, est: pd.DataFrame,
                       max_n: int | None = None, radio_km: float | None = None) -> pd.DataFrame:
    """Por evento regional dentro del radio del piloto, la estación más cercana con todas sus tormentas del evento:
    una fila por evento con inicio (de la primera), fin (de la última), total (suma) y eventos documentados. Si hay más
    que max_n, quedan las de mayor total (y siempre las que tienen un evento documentado)."""
    max_n = P["max_tormentas"] if max_n is None else max_n
    radio_km = P["radio_piloto_km"] if radio_km is None else radio_km
    d = t[t["km_piloto"] <= radio_km]
    if d.empty:
        return d
    cercana = d.sort_values(["evento", "km_piloto"]).groupby("evento", sort=False)["codigo"].first()
    d = d[d["codigo"].to_numpy() == d["evento"].map(cercana).to_numpy()]
    elegidas = d.groupby("evento", as_index=False).agg(
        codigo=("codigo", "first"), km_piloto=("km_piloto", "first"), inicio=("inicio", "min"), fin=("fin", "max"),
        total_mm=("total_mm", "sum"), i1h_mm=("i1h_mm", "max"), tormentas=("codigo", "size"),
        evento_doc=("evento_doc", lambda s: ",".join(sorted({x for v in s for x in str(v).split(",") if x}))))
    if len(elegidas) > max_n:
        doc = elegidas[elegidas["evento_doc"] != ""]
        resto = elegidas[elegidas["evento_doc"] == ""].nlargest(max_n - len(doc), "total_mm")
        elegidas = pd.concat([doc, resto])
    return elegidas.sort_values("inicio")


def representatividad(km_estacion) -> str:
    """Banda de representatividad de la lluvia de una estación para la quebrada del piloto (config.HISTORICO, U17)."""
    try:
        d = float(km_estacion)
    except (TypeError, ValueError):
        return "desconocida"
    if d != d:
        return "desconocida"
    return "local" if d <= P["km_representativa"] else "cercana" if d <= P["km_cercana"] else "regional"


def hietogramas(elegidas: pd.DataFrame, horaria: pd.DataFrame, est: pd.DataFrame) -> list[dict]:
    """Serie horaria de cada tormenta elegida (con 2 h secas a cada lado), en el formato de simulacion/escenario.py."""
    nombre = est.set_index("codigo")["nombre"].to_dict()
    hs = horaria.set_index(["codigo", "ts"])["mm"].sort_index()
    out = []
    for _, r in elegidas.iterrows():
        idx = pd.date_range(r["inicio"] - pd.Timedelta(hours=2), r["fin"] + pd.Timedelta(hours=1), freq="1h")
        s = hs.loc[r["codigo"]].reindex(idx).fillna(0.0).clip(lower=0).to_numpy()
        out.append({"evento": r["evento"], "estacion": r["codigo"], "nombre": nombre.get(r["codigo"], r["codigo"]),
                    "mm_h": s, "total_mm": float(s.sum()), "pico_mm_h": float(s.max()),
                    "con_evento": bool(r["evento_doc"]),
                    "km": round(float(r["km_piloto"]), 1), "representatividad": representatividad(r["km_piloto"])})
    return out


# ---------------------------------------------------------------------------------------------------- datos y análisis
# ---------------------------------------------------------------------------------------------------- 8. crecidas (DGA)
def lluvia_sobre(horaria: pd.DataFrame, est: pd.DataFrame, lat: float, lon: float, radio_km: float) -> pd.Series:
    """Lluvia horaria media (mm) de las estaciones CEAZA a ≤ radio_km de un punto; vacía si no hay ninguna."""
    cods = est.loc[km(est["lat"], est["lon"], lat, lon) <= radio_km, "codigo"]
    h = horaria[horaria["codigo"].isin(cods)]
    if h.empty:
        return pd.Series(dtype=float)
    return h.pivot_table(index="ts", columns="codigo", values="mm", aggfunc="sum").mean(axis=1).sort_index()


def reservorio(p: np.ndarray, k_h: float, lag_h: int) -> np.ndarray:
    """Respuesta de un reservorio lineal (constante k horas) a la lluvia p, desplazada lag horas (ganancia unitaria)."""
    a = np.exp(-1.0 / max(k_h, 1e-3))
    x = np.r_[np.zeros(lag_h), p[:len(p) - lag_h]] if lag_h else p
    return signal.lfilter([1 - a], [1, -a], x)


def _nse(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    d = ((y - y.mean()) ** 2).sum()
    return float(1 - ((y - yhat) ** 2).sum() / d) if d > 0 else float("nan")


def ajustar_reservorio(p: np.ndarray, q_exceso: np.ndarray, lags=range(0, 49), ks=None) -> dict:
    """Ajusta lag, k y la ganancia g (mínimos cuadrados, g ≥ 0) de q_exceso ≈ g·reservorio(p, k, lag); el mejor NSE."""
    from central.validacion import kge
    ks = np.geomspace(1, 240, 30) if ks is None else ks
    mejor = {"nse": -np.inf}
    for k in ks:
        for lag in lags:
            x = reservorio(p, k, lag)
            xx = float((x * x).sum())
            if xx <= 0:
                continue
            g = max(float((x * q_exceso).sum()) / xx, 0.0)
            n = _nse(q_exceso, g * x)
            if n > mejor["nse"]:
                mejor = {"nse": n, "k_h": float(k), "lag_h": int(lag), "ganancia": g, "sim": g * x}
    if mejor["nse"] == -np.inf:
        return {"nse": np.nan, "kge": np.nan, "k_h": np.nan, "lag_h": np.nan, "ganancia": np.nan}
    mejor["kge"] = kge(q_exceso, mejor.pop("sim"))
    return mejor


def recesion(q_exceso: pd.Series) -> float:
    """Constante de recesión (h): pendiente de ln(caudal sobre la base) en la rama descendente tras la punta."""
    if q_exceso.empty or q_exceso.max() <= 0:
        return float("nan")
    i = int(np.argmax(q_exceso.to_numpy()))
    baja = q_exceso.iloc[i:]
    baja = baja[(baja > 0.1 * q_exceso.max())]
    corte = np.flatnonzero(np.diff(baja.to_numpy()) > 0)                 # hasta que vuelve a subir
    baja = baja.iloc[: corte[0] + 1] if len(corte) else baja
    if len(baja) < 4:
        return float("nan")
    pend = np.polyfit(np.arange(len(baja)), np.log(baja.to_numpy()), 1)[0]
    return float(-1 / pend) if pend < 0 else float("nan")


def crecida(lluvia: pd.Series, caudal: pd.Series, area_km2: float | None = None) -> dict | None:
    """Respuesta del caudal a la lluvia de un evento (series horarias con el mismo índice de tiempo)."""
    idx = caudal.index
    p = lluvia.reindex(idx).fillna(0.0).to_numpy()
    q = caudal.interpolate(limit=3).to_numpy()
    if np.isnan(q).mean() > 0.2 or p.sum() <= 0:
        return None
    q = pd.Series(q, index=idx).ffill().bfill()
    t_lluvia = int(np.flatnonzero(p > 0)[0])
    base = float(q.iloc[: max(t_lluvia, 1)].min()) if t_lluvia > 0 else float(q.iloc[:6].min())
    exceso = (q - base).clip(lower=0)
    i_pico = int(np.argmax(q.to_numpy()))
    centro = float((np.arange(len(p)) * p).sum() / p.sum())
    r = {"lluvia_mm": float(p.sum()), "lluvia_max_1h_mm": float(p.max()), "caudal_base_m3s": base,
         "caudal_max_m3s": float(q.max()), "punta": idx[i_pico], "retardo_punta_h": float(i_pico - centro),
         "respuesta": bool(q.max() - base > max(0.5, 0.2 * base)), "recesion_h": recesion(exceso)}
    volumen = float(exceso.sum()) * 3600.0                                  # m³
    r["coef_escorrentia"] = (volumen / (r["lluvia_mm"] / 1000 * area_km2 * 1e6)
                             if area_km2 and r["lluvia_mm"] > 0 else float("nan"))
    if r["respuesta"]:
        a = ajustar_reservorio(p, exceso.to_numpy())
        r.update({"reservorio_k_h": a["k_h"], "reservorio_lag_h": a["lag_h"], "nse": a["nse"], "kge": a["kge"]})
    else:
        r.update({"reservorio_k_h": np.nan, "reservorio_lag_h": np.nan, "nse": np.nan, "kge": np.nan})
    return r


def crecidas(t: pd.DataFrame, horaria: pd.DataFrame, est: pd.DataFrame, caudal: pd.DataFrame,
             est_dga: pd.DataFrame, radio_km: float | None = None) -> pd.DataFrame:
    """Una fila por (evento regional, estación DGA con datos) con la respuesta del caudal a la lluvia del entorno."""
    radio_km = P["radio_caudal_km"] if radio_km is None else radio_km
    filas = []
    if caudal.empty or t.empty:
        return pd.DataFrame()
    caudal = caudal.assign(ts=pd.to_datetime(caudal["ts"], utc=True))
    ev = t.groupby("evento").agg(inicio=("inicio", "min"), fin=("fin", "max"))
    for r in est_dga.itertuples():
        q_est = caudal[caudal["codigo"] == r.codigo].set_index("ts")["caudal_m3s"].sort_index()
        if q_est.dropna().empty:
            continue
        ll = lluvia_sobre(horaria, est, r.lat, r.lon, radio_km)
        if ll.empty:
            continue
        for e, (ini, fin) in ev[(ev["fin"] >= q_est.index.min()) & (ev["inicio"] <= q_est.index.max())].iterrows():
            idx = pd.date_range(ini.floor("h") - pd.Timedelta(hours=P["caudal_antes_h"]),
                                fin.ceil("h") + pd.Timedelta(hours=P["caudal_despues_h"]), freq="1h")
            q = q_est.reindex(idx)
            if q.notna().mean() < 0.8 or ll.reindex(idx).fillna(0).sum() < P["min_mm"]:
                continue
            c = crecida(ll.reindex(idx), q, getattr(r, "area_km2", None))
            if c:
                filas.append({"codigo": r.codigo, "estacion": r.nombre, "evento": e, **c,
                              "provisorio": bool(caudal.loc[caudal["codigo"] == r.codigo, "provisorio"].any())})
    return pd.DataFrame(filas)


def calibracion(cr: pd.DataFrame, area: dict | None = None) -> pd.DataFrame:
    """Resumen por estación de las crecidas con respuesta: lo que se compara con los parámetros del simulador."""
    if cr.empty:
        return pd.DataFrame()
    r = cr[cr["respuesta"]]
    if r.empty:
        return pd.DataFrame()
    out = r.groupby(["codigo", "estacion"]).agg(
        crecidas=("evento", "size"), retardo_punta_h=("retardo_punta_h", "median"), recesion_h=("recesion_h", "median"),
        reservorio_k_h=("reservorio_k_h", "median"), reservorio_lag_h=("reservorio_lag_h", "median"),
        coef_escorrentia=("coef_escorrentia", "median"), nse=("nse", "median"), kge=("kge", "median"),
        provisorio=("provisorio", "any")).reset_index()
    out["area_km2"] = out["codigo"].map(area or {})
    return out


def _leer() -> dict[str, pd.DataFrame]:
    q = A.consultar
    return {"est": q("SELECT codigo, nombre, lat, lon, cota_m FROM historico.estacion WHERE fuente = 'ceazamet'"),
            "horaria": q("SELECT codigo, ts, mm FROM historico.lluvia_horaria_valida WHERE fuente = 'ceazamet'"),
            "diaria": q("SELECT codigo, dia, mm FROM historico.lluvia_diaria_valida WHERE fuente = 'ceazamet'"),
            "mensual": q("""SELECT m.codigo, m.mes, m.mm FROM historico.lluvia_mensual m
                            WHERE m.fuente = 'ceazamet' AND m.mm >= 0 AND NOT EXISTS (SELECT 1 FROM historico.estacion_excluida x
                            WHERE x.fuente = m.fuente AND x.codigo = m.codigo)"""),
            "eventos": q("SELECT id, fecha, lugar, lat, lon, tipo, confianza, fuente FROM historico.evento ORDER BY fecha"),
            **_leer_caudal()}


def _leer_caudal() -> dict[str, pd.DataFrame]:
    """Caudal de la DGA (vacío si todavía no se carga o falta la migración 023)."""
    try:
        return {"caudal": A.consultar("SELECT codigo, ts, caudal_m3s, provisorio FROM historico.caudal_horario "
                                      "WHERE fuente = 'dga'"),
                "est_dga": A.consultar("SELECT codigo, nombre, lat, lon, area_km2 FROM historico.estacion WHERE fuente = 'dga'")}
    except Exception:                                    # noqa: BLE001 — sin la tabla todavía
        return {"caudal": pd.DataFrame(), "est_dga": pd.DataFrame()}


def disponible() -> bool:
    try:
        return bool(A.disponible() and A.filas("SELECT 1 FROM historico.lluvia_horaria LIMIT 1"))
    except Exception:                                    # noqa: BLE001 — sin esquema historico todavía
        return False


def analizar(datos: dict | None = None, guardar: bool = True) -> dict:
    """Corre los 6 análisis y guarda gold_hist_tormentas, gold_hist_eventos, gold_hist_frecuencia,
    gold_hist_umbrales y gold_hist_resumen. Devuelve el resumen."""
    d = datos or _leer()
    est, horaria, eventos = d["est"], d["horaria"], d["eventos"]
    horaria = horaria.assign(ts=pd.to_datetime(horaria["ts"], utc=True))
    lat0, lon0 = piloto()
    est = est.assign(km_piloto=km(est["lat"], est["lon"], lat0, lon0))

    t = tormentas(horaria)
    t["evento"] = eventos_regionales(t)
    t["km_piloto"] = t["codigo"].map(est.set_index("codigo")["km_piloto"])
    t["evento_doc"] = etiquetar(t, est, eventos)

    maximos = maximos_anuales(d["diaria"], d["mensual"])
    fr = frecuencia(maximos)
    g = fr.set_index("codigo")[["mu", "beta"]] if not fr.empty else pd.DataFrame(columns=["mu", "beta"])
    t["T_24h_anios"] = [float(periodo_retorno(r.i24h_mm / HERSHFIELD, *g.loc[r.codigo])) if r.codigo in g.index else np.nan
                        for r in t.itertuples()]

    # umbrales, evaluados por evento regional en el entorno del piloto
    caine_b = P["umbrales_literatura"]["Caine (1980)"][1]
    umbrales = {n: ("literatura", a, b) for n, (a, b) in P["umbrales_literatura"].items()}
    a_env = envolvente(t[t["km_piloto"] <= P["radio_piloto_km"]], caine_b)
    if a_env is not None:
        umbrales["Envolvente de los eventos documentados"] = ("empírico", a_env, caine_b)
    for n, (_, a, b) in umbrales.items():
        t[f"supera:{n}"] = supera(t, a, b)
    # umbral regional (Mardones, 2019) y regla de disparo del simulador: no son líneas I = a·D^b
    u_reg = C.UMBRAL_REGIONAL
    n_reg, n_sim = UMBRAL_MARDONES, UMBRAL_SIMULADOR
    t["p_regional"] = prob_regional(t, d["diaria"])
    t[f"supera:{n_reg}"] = t["p_regional"] >= u_reg["corte"]
    t[f"supera:{n_sim}"] = t["i1h_mm"] >= P["regla_simulador_mm_1h"]
    especiales = {n_reg: ("regional", lluvia_dia_regional(u_reg["corte"]),
                          f"{u_reg['fuente']}; P ≥ {u_reg['corte']:g} con isoterma de {u_reg['isoterma_ref_m']:.0f} m "
                          f"(los nodos no la miden); la lluvia indicada es sin lluvia el día anterior"),
                  n_sim: ("simulador", np.nan, f"simulacion/hidrologia.py: ≥ {P['regla_simulador_mm_1h']:g} mm en 1 h "
                                               "(sin la condición de humedad, que no hay en el registro)")}
    agregados = dict(inicio=("inicio", "min"), fin=("fin", "max"), estaciones=("codigo", "nunique"),
                     total_max_mm=("total_mm", "max"), i1h_max_mm=("i1h_mm", "max"), i24h_max_mm=("i24h_mm", "max"),
                     T_24h_max_anios=("T_24h_anios", "max"), p_regional_max=("p_regional", "max"),
                     documentados=("evento_doc", lambda s: ",".join(sorted({x for v in s for x in v.split(",") if x}))),
                     **{f"supera:{n}": (f"supera:{n}", "any") for n in [*umbrales, *especiales]})
    zona = t[t["km_piloto"] <= P["radio_piloto_km"]]
    ev = zona.groupby("evento").agg(**agregados)
    ev["con_evento"] = ev["documentados"] != ""
    n_doc = int(ev["con_evento"].sum())
    region = t.groupby("evento").agg(**agregados)            # toda la región: aquí cuentan los eventos de Mardones (2019)
    region["con_evento"] = region["documentados"] != ""
    n_doc_reg = int(region["con_evento"].sum())
    tabla_u = []
    for ambito, tabla, n_d in (("zona del piloto", ev, n_doc), ("región", region, n_doc_reg)):
        pre = "" if n_d >= MIN_EVENTOS_UMBRAL else (f"; PRELIMINAR: {n_d} evento(s) documentado(s), "
                                                     f"se necesitan ≥ {MIN_EVENTOS_UMBRAL}")
        for n, (tipo, a, b) in umbrales.items():
            nota = ("publicado; evaluado con los eventos documentados" if tipo == "literatura" else
                    "pasa por el evento documentado más débil de la zona del piloto")
            tabla_u.append({"umbral": n, "tipo": tipo, "ambito": ambito, "a": a, "b": b,
                            "lluvia_24h_mm": a * 24 ** b * 24, **evaluar_umbral(tabla, f"supera:{n}"),
                            "eventos_documentados": n_d, "nota": nota + pre})
        for n, (tipo, mm24, nota) in especiales.items():
            tabla_u.append({"umbral": n, "tipo": tipo, "ambito": ambito, "a": np.nan, "b": np.nan, "lluvia_24h_mm": mm24,
                            **evaluar_umbral(tabla, f"supera:{n}"), "eventos_documentados": n_d, "nota": nota + pre})

    eleg = para_entrenamiento(t, horaria, est)
    clave = set(zip(eleg["evento"], eleg["codigo"]))
    t["en_entrenamiento"] = [(e, c) in clave for e, c in zip(t["evento"], t["codigo"])]

    cr = crecidas(t, horaria, est, d.get("caudal", pd.DataFrame()), d.get("est_dga", pd.DataFrame()))
    est_dga = d.get("est_dga", pd.DataFrame())
    cal = calibracion(cr, est_dga.set_index("codigo")["area_km2"].to_dict() if not est_dga.empty else {})

    resumen = {"analizado": datetime.now().isoformat(timespec="seconds"), "estaciones": int(horaria["codigo"].nunique()),
               "tormentas": int(len(t)), "eventos_regionales": int(t["evento"].nunique()),
               "eventos_zona_piloto": int(len(ev)), "eventos_documentados": int(len(eventos)),
               "eventos_documentados_en_zona": n_doc, "eventos_documentados_en_region": n_doc_reg,
               "estaciones_gumbel": int(len(fr)),
               "tormentas_entrenamiento": int(len(eleg)), "tormentas_reales_en_entrenamiento": int(t["en_entrenamiento"].sum()),
               "radio_piloto_km": P["radio_piloto_km"],
               "estaciones_dga_con_datos": int(d.get("caudal", pd.DataFrame()).get("codigo", pd.Series(dtype=str)).nunique()),
               "crecidas_analizadas": int(len(cr)), "crecidas_con_respuesta": int(cr["respuesta"].sum()) if len(cr) else 0,
               "piloto": [lat0, lon0]}
    if guardar:
        col_sup = [c for c in t.columns if c.startswith("supera:")]
        A.escribir("gold_hist_tormentas", t.drop(columns=col_sup).assign(
            supera_umbrales=t[col_sup].apply(lambda r: [c[7:] for c, v in r.items() if v], axis=1)))
        col_ev = [f"supera:{n}" for n in [*umbrales, *especiales]]
        A.escribir("gold_hist_eventos", ev.drop(columns=col_ev).assign(
            supera_umbrales=ev[col_ev].apply(
                lambda r: [c[7:] for c, v in r.items() if v], axis=1)).reset_index())
        A.escribir("gold_hist_frecuencia", fr.merge(est[["codigo", "nombre", "km_piloto"]], on="codigo", how="left"))
        A.escribir("gold_hist_maximos", maximos)
        A.escribir("gold_hist_umbrales", pd.DataFrame(tabla_u))
        A.escribir("gold_hist_crecidas", cr if len(cr) else pd.DataFrame({"codigo": pd.Series(dtype=str)}))
        A.escribir("gold_hist_calibracion", cal if len(cal) else pd.DataFrame({"codigo": pd.Series(dtype=str)}))
        A.escribir("gold_hist_resumen", pd.DataFrame([{"clave": k, "valor": json.dumps(v)} for k, v in resumen.items()]))
    return resumen


def tormentas_reales() -> list[dict]:
    """Hietogramas para la historia de entrenamiento (simulacion/escenario.py), desde la base. [] si no hay datos."""
    if not disponible():
        return []
    d = _leer()
    horaria = d["horaria"].assign(ts=pd.to_datetime(d["horaria"]["ts"], utc=True))
    lat0, lon0 = piloto()
    est = d["est"].assign(km_piloto=km(d["est"]["lat"], d["est"]["lon"], lat0, lon0))
    t = tormentas(horaria)
    t["evento"] = eventos_regionales(t)
    t["km_piloto"] = t["codigo"].map(est.set_index("codigo")["km_piloto"])
    t["evento_doc"] = etiquetar(t, est, d["eventos"])
    return hietogramas(para_entrenamiento(t, horaria, est), horaria, est)


def simulacion_vs_documentados(colocadas: list[dict], aluviones: dict, indice0: pd.Timestamp) -> dict:
    """Con la historia simulada: para cada lluvia real insertada, ¿el simulador formó un aluvión en la cabecera?
    Se compara con los eventos documentados: la única comprobación del simulador que no es circular."""
    llegadas = [indice0 + pd.Timedelta(minutes=int(x["i_llegada"])) for v in aluviones.values() for x in v]
    filas = []
    for c in colocadas:
        ini = pd.Timestamp(c["inicio"])
        fin = ini + pd.Timedelta(hours=int(c.get("horas", len(c.get("mm_h", [])))) + 3)
        filas.append({"evento": c["evento"], "estacion": c["estacion"], "documentado": bool(c.get("con_evento")),
                      "aluvion_simulado": any(ini <= x <= fin for x in llegadas)})
    f = pd.DataFrame(filas)
    if f.empty:
        return {}
    doc, sim = f["documentado"], f["aluvion_simulado"]
    return {"lluvias_reales": int(len(f)), "documentados": int(doc.sum()),
            "documentados_reproducidos": int((doc & sim).sum()), "aluviones_sin_registro": int((~doc & sim).sum()),
            "eventos": f[doc | sim].to_dict("records")}


def resumen() -> dict:
    if "gold_hist_resumen" not in A.tablas():
        return {}
    return {r["clave"]: json.loads(r["valor"]) for r in A.filas("SELECT clave, valor FROM gold_hist_resumen")}


def main():
    if not disponible():
        raise SystemExit("No hay lluvia en el esquema historico: python -m herramientas.descarga_ceaza")
    A.migrar()
    r = analizar()
    for k, v in r.items():
        print(f"{k:>30}: {v}")
    print(A.consultar("SELECT umbral, aciertos, omisiones, falsas_alarmas, deteccion, razon_falsas_alarmas, nota "
                      "FROM gold_hist_umbrales").to_string(index=False))


if __name__ == "__main__":
    main()
