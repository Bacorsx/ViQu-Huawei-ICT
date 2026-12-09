"""Capa Gold: series agregadas, alertas, eventos, tendencia y métricas de red."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

import config as C
from comun import almacen
from comun.reglas import evaluar, con_histeresis


def mann_kendall(x: np.ndarray, por_unidad: float = 12.0) -> dict:
    """Prueba de Mann-Kendall (Mann, 1945; Kendall, 1975), sin corrección por empates, con la pendiente de Sen.
    por_unidad: pasos por unidad de la pendiente (12 = paso de 5 min → por hora; 1 = por paso, p. ej. por año)."""
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    n = len(x)
    if n < 8:
        return {"tendencia": "sin datos", "p": np.nan, "z": np.nan, "pendiente": np.nan, "pendiente_cm_h": np.nan}
    s = np.sign(x[None, :] - x[:, None])[np.triu_indices(n, 1)].sum()
    var = n * (n - 1) * (2 * n + 5) / 18
    z = (s - np.sign(s)) / np.sqrt(var) if s != 0 else 0.0
    p = 2 * (1 - norm.cdf(abs(z)))
    i, j = np.triu_indices(n, 1)
    sen = np.median((x[j] - x[i]) / (j - i)) * por_unidad  # pendiente de Sen (cm/h con paso de 5 min)
    t = "creciente" if (p < 0.05 and z > 0) else "decreciente" if (p < 0.05 and z < 0) else "sin tendencia"
    return {"tendencia": t, "p": float(p), "z": float(z), "pendiente": float(sen), "pendiente_cm_h": float(sen)}


def serie_5min(sil: pd.DataFrame) -> pd.DataFrame:
    out = []
    for nid, g in sil.groupby("node_id"):
        g = g.set_index("ts").sort_index()
        r = pd.DataFrame({
            "nivel_cm": g["nivel_kf"].resample("5min").last(),
            "nivel_crudo_cm": g["nivel_crudo_cm"].resample("5min").median(),
            "lluvia_mm": g["lluvia_mm"].resample("5min").sum(),
            "humedad_pct": g["humedad_pct"].resample("5min").mean(),
            "bateria_mv": g["bateria_mv"].resample("5min").last(),
            "rssi_dbm": g["rssi_dbm"].resample("5min").mean(),
            "kalman_K": g["K"].resample("5min").last(),
            "kalman_P": g["P"].resample("5min").last(),
            "lecturas": g["seq"].resample("5min").count(),
            "vib_nivel": g["vib_nivel"].resample("5min").max(),
        })
        r["sin_datos"] = r["lecturas"] == 0
        r["nivel_cm"] = r["nivel_cm"].ffill(limit=6)
        r["humedad_pct"] = r["humedad_pct"].interpolate(limit=12)
        for h in (1, 3, 6):
            r[f"lluvia_{h}h_mm"] = r["lluvia_mm"].rolling(12 * h, min_periods=1).sum()
        for m in (15, 30, 60):
            w = r["nivel_cm"].rolling(m // 5, min_periods=1)
            r[f"nivel_media_{m}m"] = w.mean()
            r[f"nivel_std_{m}m"] = w.std()
        r["nivel_q25_60m"] = r["nivel_cm"].rolling(12, min_periods=1).quantile(0.25)
        r["nivel_q75_60m"] = r["nivel_cm"].rolling(12, min_periods=1).quantile(0.75)
        r["subida_15min_cm"] = r["nivel_cm"] - r["nivel_cm"].shift(3)
        # el cable de ruptura queda cortado tras activarse: cuenta como alerta roja solo
        # durante 2 h desde el corte; después es un aviso técnico de mantención
        trip = g["flags_txt"].str.contains("trip_wire").astype(float).resample("5min").max().fillna(0).astype(bool).cummax()
        if trip.any():
            t_corte = trip.idxmax()
            trip = trip & (trip.index < t_corte + pd.Timedelta(hours=2))
        vibn = r["vib_nivel"].fillna(0).astype(int)
        est = [evaluar(n, s, l, tw, v, dato_dudoso=n != n) for n, s, l, tw, v in
               zip(r["nivel_cm"], r["subida_15min_cm"], r["lluvia_1h_mm"], trip, vibn)]
        vigente, bajadas, alertas = "VERDE", 0, []
        for e in est:                       # misma histéresis que la capa crítica
            vigente, bajadas = con_histeresis(vigente, e[0], bajadas)
            alertas.append(vigente)
        r["alerta"] = alertas
        r["motivos"] = ["; ".join(e[1]) for e in est]
        r["node_id"] = nid
        out.append(r.reset_index())
    return pd.concat(out, ignore_index=True)


def eventos(serie: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for nid, g in serie.groupby("node_id"):
        activo = g["alerta"].isin(("AMARILLO", "ROJO")).to_numpy()
        # une alertas separadas por menos de 2 h en un mismo evento
        grupo = (pd.Series(activo).rolling(24, min_periods=1).max().astype(bool))
        ids = (grupo != grupo.shift()).cumsum()
        for _, ev in g.groupby(ids.to_numpy()):
            if not ev["alerta"].isin(("AMARILLO", "ROJO")).any():
                continue
            filas.append({"node_id": nid, "ts_inicio": ev["ts"].iloc[0], "ts_fin": ev["ts"].iloc[-1],
                          "duracion_h": round((ev["ts"].iloc[-1] - ev["ts"].iloc[0]).total_seconds() / 3600, 1),
                          "nivel_max_cm": round(ev["nivel_cm"].max(), 1),
                          "lluvia_total_mm": round(ev["lluvia_mm"].sum(), 1),
                          "alerta_max": "ROJO" if (ev["alerta"] == "ROJO").any() else "AMARILLO"})
    return pd.DataFrame(filas)


def red(estado: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for nid, g in estado.groupby("node_id"):
        esperadas = g["seq"].max() - g["seq"].min() + 1
        ult = g.sort_values("ts").iloc[-1]
        filas.append({"node_id": nid, "nombre": C.NODOS[nid]["nombre"], "rol": C.NODOS[nid]["rol"],
                      "tramas_unicas": len(g), "tramas_esperadas": int(esperadas),
                      "pdr_pct": round(100 * len(g) / esperadas, 2),
                      "rssi_medio_dbm": round(g["rssi_dbm"].mean(), 1), "rssi_p10_dbm": round(g["rssi_dbm"].quantile(0.1), 1),
                      "snr_medio_db": round(g["snr_db"].mean(), 1), "snr_p10_db": round(g["snr_db"].quantile(0.1), 1),
                      "saltos": int(g["saltos"].mode().iloc[0]),
                      "bytes_aire_medio": round(g["bytes_aire"].mean(), 1),
                      "latencia_p50_s": round(g["latencia_s"].median(), 2), "latencia_p95_s": round(g["latencia_s"].quantile(0.95), 2),
                      "bateria_ultima_mv": int(ult["bateria_mv"]), "bateria_min_mv": int(g["bateria_mv"].min()),
                      "ts_ultima": ult["ts"], "lat": C.NODOS[nid]["lat"], "lon": C.NODOS[nid]["lon"]})
    return pd.DataFrame(filas)


ARRANQUE = pd.Timedelta(days=1)     # modo en vivo: Silver previo para las ventanas móviles (lluvia 6 h, histéresis)


def construir_gold(desde: pd.Timestamp | None = None) -> dict:
    """Toda la historia o, con `desde` (modo en vivo), solo el tramo desde ese instante (gold_red describe ese tramo)."""
    if desde is not None:
        return _gold_desde(desde)
    sil = almacen.consultar("SELECT * FROM silver_lecturas")
    estado = almacen.consultar("SELECT * FROM silver_estado_nodos")
    rech = almacen.leer_carpeta(C.CUARENTENA)

    serie = serie_5min(sil)
    ev = eventos(serie)
    rd = red(estado)
    tend = []
    if C.EXPLORATORIO["mann_kendall"]:          # exploratorio (diagnóstico p. 26): fuera del camino productivo
        for nid, g in serie.groupby("node_id"):
            mk = mann_kendall(g["nivel_cm"].tail(72).to_numpy())   # últimas 6 h
            tend.append({"node_id": nid, "ventana": "6 h", **mk})
    bat = estado.set_index("ts").groupby("node_id")["bateria_mv"].resample("1h").last().reset_index()

    almacen.escribir("gold_serie_5min", serie)
    almacen.escribir("gold_eventos", ev)
    almacen.escribir("gold_red", rd)
    if tend:
        almacen.escribir("gold_tendencia", pd.DataFrame(tend))
    almacen.escribir("gold_bateria_1h", bat)
    almacen.escribir("gold_cuarentena", rech if len(rech) else pd.DataFrame({"motivo": pd.Series(dtype=str)}))
    return {"filas_5min": len(serie), "eventos": len(ev), "rechazados": len(rech)}


def _gold_desde(desde: pd.Timestamp) -> dict:
    ini = desde - ARRANQUE
    sil = almacen.consultar("SELECT * FROM silver_lecturas WHERE ts >= ?", [ini])
    estado = almacen.consultar("SELECT * FROM silver_estado_nodos WHERE ts >= ?", [desde])
    if sil.empty:
        return {"filas_5min": 0}
    serie = serie_5min(sil)
    ev = eventos(serie)
    nueva = serie[serie["ts"] >= desde]
    almacen.escribir("gold_serie_5min", nueva, "append", ("ts", desde))
    ev_nuevos = ev[ev["ts_inicio"] >= desde] if len(ev) else ev
    con_columna = bool(almacen.filas("SELECT 1 FROM information_schema.columns WHERE table_name = 'gold_eventos' "
                                     "AND column_name = 'ts_inicio'"))
    if con_columna:                     # quita los eventos de la corrida anterior y agrega los recalculados
        almacen.escribir("gold_eventos", ev_nuevos, "append", ("ts_inicio", desde))
    elif len(ev_nuevos):                # la historia no tenía eventos: la tabla se crea con estos
        almacen.escribir("gold_eventos", ev_nuevos)
    if len(estado):
        almacen.escribir("gold_red", red(estado))
        bat = estado.set_index("ts").groupby("node_id")["bateria_mv"].resample("1h").last().reset_index()
        almacen.escribir("gold_bateria_1h", bat, "append", ("ts", desde))
    return {"filas_5min": len(nueva), "eventos": len(ev_nuevos)}
