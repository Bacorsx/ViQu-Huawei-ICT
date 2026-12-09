"""Enlace LoRa medido frente al plan de red (falencias A2 y E1: «el alcance es de ficha técnica»).

Lee las tramas que el gateway real guardó en Bronze (C.BRONZE, Parquet con rssi_dbm, snr_db, saltos y seq) y calcula,
por nodo: tramas recibidas, entrega de paquetes (PDR, por los huecos del contador seq), RSSI y SNR (mediana y p10),
y los compara con lo que predijo herramientas/planificar_red.py (geo/red_<fase>.json). Un margen medido por debajo de
config.RED["margen_min_db"] indica que el salto no está «cerrado» y necesita repetidor o antena.

    python -m herramientas.banco.enlace                     # todo el Bronze
    python -m herramientas.banco.enlace --desde 2027-03-01
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

import config as C

# sensibilidad típica de los transceptores LoRa de Semtech a BW 125 kHz (orden de magnitud): límite de demodulación por SF
SENSIBILIDAD_DBM = {7: -124.0, 8: -127.0, 9: -130.0, 10: -133.0, 11: -135.5, 12: -137.0}


def leer_bronze(desde: str | None = None) -> pd.DataFrame:
    archivos = sorted(C.BRONZE.rglob("*.parquet"))
    if not archivos:
        return pd.DataFrame()
    df = pd.concat([pd.read_parquet(a) for a in archivos], ignore_index=True)
    if desde:
        df = df[pd.to_datetime(df["rx_epoch"], unit="s", utc=True) >= pd.Timestamp(desde, tz="UTC")]
    return df


def pdr(seqs: pd.Series) -> float:
    s = np.sort(seqs.dropna().astype(int).unique())
    if len(s) < 2:
        return float("nan")
    return float(len(s) / (s[-1] - s[0] + 1))


def plan_por_nodo() -> dict:
    try:
        plan = json.loads(C.RED_PLAN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for e in plan.get("enlaces", []):
        if e.get("usado"):
            for nodo in (e["a"], e["b"]):
                out.setdefault(int(nodo), []).append({"con": e["b"] if nodo == e["a"] else e["a"], "d_km": e["d_km"],
                                                      "rssi_pred_dbm": e.get("rssi_dbm"), "margen_pred_db": e.get("margen_db")})
    return out


def informe(df: pd.DataFrame) -> list[dict]:
    plan = plan_por_nodo()
    limite = SENSIBILIDAD_DBM.get(C.LORA["sf"], -133.0)
    filas = []
    for nid, g in df.groupby("node_id"):
        rssi, snr = g["rssi_dbm"].dropna(), g["snr_db"].dropna()
        fila = {"node_id": int(nid), "tramas": int(len(g)), "pdr": pdr(g["seq"]),
                "rssi_mediana_dbm": float(rssi.median()) if len(rssi) else None,
                "rssi_p10_dbm": float(rssi.quantile(0.1)) if len(rssi) else None,
                "snr_mediana_db": float(snr.median()) if len(snr) else None,
                "saltos_moda": int(g["saltos"].mode().iloc[0]) if g["saltos"].notna().any() else None}
        if fila["rssi_p10_dbm"] is not None:
            fila["margen_p10_db"] = round(fila["rssi_p10_dbm"] - limite, 1)
            fila["cerrado"] = fila["margen_p10_db"] >= C.RED["margen_min_db"]
        if plan.get(int(nid)):
            fila["plan"] = plan[int(nid)]
        filas.append(fila)
    return filas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--desde")
    a = ap.parse_args()
    df = leer_bronze(a.desde)
    if df.empty:
        raise SystemExit(f"no hay tramas en {C.BRONZE}: correr el gateway real (python -m gateway.rns_gateway --puerto …)")
    r = informe(df)
    print(json.dumps(r, indent=1, ensure_ascii=False, default=float))
    C.SITIO_DIR.mkdir(parents=True, exist_ok=True)
    (C.SITIO_DIR / "enlace_medido.json").write_text(json.dumps(r, indent=1, ensure_ascii=False, default=float), "utf-8")


if __name__ == "__main__":
    main()
