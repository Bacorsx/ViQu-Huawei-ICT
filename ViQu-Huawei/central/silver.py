"""Capa Silver: lee Bronze de la base (bronze_trama), valida esquema y rangos, deduplica y aplica el filtro de Kalman."""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as C
from comun import almacen
from comun.kalman import KalmanNivel, hay_respaldo

COLUMNAS = ["rx_epoch", "node_id", "seq", "timestamp", "bateria_mv", "distancia_cm", "lluvia_mm",
            "humedad_pct", "flags", "flags_txt", "rssi_dbm", "snr_db", "saltos", "via_node", "latencia_s", "proc_ms", "bytes_aire",
            "vib_nivel"]
OPCIONALES = ("vib_nivel",)
ARRANQUE = pd.Timedelta(days=1)     # modo en vivo: Bronze previo que se relee para que el filtro de Kalman arranque


def construir_silver(desde: pd.Timestamp | None = None) -> dict:
    """Toda la historia o, con `desde` (modo en vivo), solo lo recibido desde ese instante: relee Bronze desde
    `desde` − ARRANQUE y reemplaza en Silver únicamente las filas con ts ≥ desde."""
    from central.carga import leer_bronze
    bronze = leer_bronze(None if desde is None else desde - ARRANQUE)
    if bronze.empty:
        return {"bronze": 0}
    for c in OPCIONALES:
        if c not in bronze.columns:
            bronze[c] = 0
    faltan = set(COLUMNAS) - set(bronze.columns)
    if faltan:
        raise ValueError(f"Bronze sin columnas {faltan}")
    n_bronze = len(bronze)
    bronze = bronze[COLUMNAS].copy()
    bronze["flags_txt"] = bronze["flags_txt"].fillna("")

    # 1) deduplicación: misma (node_id, seq) o misma (node_id, timestamp) llegó por más de una ruta de la malla
    #    o reenviada desde el búfer del gateway (diagnóstico: clave compuesta Node_ID + Timestamp)
    bronze = bronze.sort_values("rx_epoch")
    dup = bronze.duplicated(["node_id", "seq"], keep="first") | bronze.duplicated(["node_id", "timestamp"], keep="first")
    df = bronze[~dup].copy()

    # 2) validación de rangos físicos
    df["ts"] = pd.to_datetime(df["timestamp"], unit="s", utc=True)
    # batería: LiFePO4 (2,5–3,65 V) o Li-ion (hasta 4,4 V); humedad vacía en los repetidores (sin sensor)
    df = df[(df["bateria_mv"].between(2500, 4400)) & (df["humedad_pct"].isna() | df["humedad_pct"].between(0, 100))]

    # 3) estado técnico de todos los nodos (incluye repetidor)
    estado = df[["ts", "node_id", "seq", "bateria_mv", "flags", "flags_txt", "rssi_dbm", "snr_db",
                 "saltos", "latencia_s", "proc_ms", "bytes_aire"]].copy()

    # 4) lecturas de sensores: nivel = altura de montaje - distancia, más Kalman
    partes = []
    for nid, g in df[df["node_id"].map(lambda n: C.NODOS[n]["rol"] == "sensor")].groupby("node_id"):
        g = g.sort_values("timestamp").copy()
        altura = C.NODOS[nid]["altura_sensor_cm"]
        valida = (g["distancia_cm"] != 0xFFFF) & g["distancia_cm"].between(20, altura + 20) & ~g["flags_txt"].str.contains("falla_sensor")
        g["nivel_crudo_cm"] = np.where(valida, altura - g["distancia_cm"], np.nan)
        g["lectura_valida"] = valida
        kf = KalmanNivel(**C.KALMAN_FILTRO)
        # el mismo respaldo que usa la capa crítica, para que el recálculo histórico dé lo mismo que en línea
        vib = g["vib_nivel"].fillna(0).astype(int)
        trip = g["flags_txt"].map(lambda f: isinstance(f, str) and "trip_wire" in f)
        # el cable de ruptura cuenta solo en las 2 h siguientes al primer corte (igual que gateway/capa_critica.py)
        t_corte = g["timestamp"][trip].min() if trip.any() else None
        reciente = (g["timestamp"] - t_corte < C.TRIP_ACTIVO_S) & trip if t_corte is not None else trip & False
        res = [kf.paso(t, None if np.isnan(z) else z, corroborado=hay_respaldo(v, tr))
               for t, z, v, tr in zip(g["timestamp"], g["nivel_crudo_cm"], vib, reciente)]
        g = pd.concat([g.reset_index(drop=True), pd.DataFrame(res)], axis=1)
        partes.append(g)
    if not partes:
        return {"bronze": n_bronze, "silver_sensores": 0}
    sil = pd.concat(partes, ignore_index=True)
    sil = sil.drop(columns=["timestamp"])

    if desde is None:
        almacen.escribir("silver_lecturas", sil)
        almacen.escribir("silver_estado_nodos", estado)
    else:
        sil, estado = sil[sil["ts"] >= desde], estado[estado["ts"] >= desde]
        almacen.escribir("silver_lecturas", sil, "append", ("ts", desde))
        almacen.escribir("silver_estado_nodos", estado, "append", ("ts", desde))
    resumen = {"bronze": n_bronze, "duplicados_extra": int(dup.sum()), "silver_sensores": len(sil),
               "lecturas_invalidas": int((~sil["lectura_valida"]).sum()), "atipicos_kalman": int(sil["atipico"].sum())}
    return resumen
