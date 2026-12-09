"""Descarga de la batería y autonomía sin sol (falencia A4: la meta de > 48 h no está medida).

Usa el voltaje que cada nodo informa en su trama (bateria_mv, Bronze del gateway) o un CSV del banco (ts_utc, mv) con
el panel tapado. Ajusta una recta a la tensión en la zona plana de la LiFePO4 y estima cuántas horas faltan para llegar
al corte (por defecto 3.000 mV). La curva de la LiFePO4 es plana: la estimación es conservadora solo si la prueba
dura al menos 48 h.

    python -m herramientas.banco.energia                     # todos los nodos, desde Bronze
    python -m herramientas.banco.energia --csv banco_n01.csv
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

import config as C
from herramientas.banco.enlace import leer_bronze

CORTE_MV = 3000.0


def autonomia(ts: pd.Series, mv: pd.Series, corte_mv: float = CORTE_MV) -> dict:
    t = pd.to_datetime(ts, utc=True)
    h = (t - t.min()).dt.total_seconds().to_numpy() / 3600
    v = mv.to_numpy(float)
    ok = ~np.isnan(v)
    h, v = h[ok], v[ok]
    if len(h) < 3 or h.max() - h.min() < 1:
        return {"horas_medidas": float(h.max() - h.min()) if len(h) else 0.0, "aviso": "muy pocos datos"}
    pend, _ = np.polyfit(h, v, 1)
    r = {"horas_medidas": round(float(h.max() - h.min()), 1), "mv_inicial": float(v[0]), "mv_final": float(v[-1]),
         "pendiente_mv_h": round(float(pend), 3)}
    if pend < 0:
        r["horas_hasta_corte"] = round(float((v[-1] - corte_mv) / -pend), 1)
        r["cumple_48h"] = r["horas_medidas"] + r["horas_hasta_corte"] >= 48
    r["prueba_suficiente"] = r["horas_medidas"] >= 48
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", help="CSV de banco con columnas ts_utc, mv")
    ap.add_argument("--corte-mv", type=float, default=CORTE_MV)
    a = ap.parse_args()
    if a.csv:
        d = pd.read_csv(a.csv)
        res = {"banco": autonomia(d["ts_utc"], d["mv"], a.corte_mv)}
    else:
        df = leer_bronze()
        if df.empty:
            raise SystemExit("no hay tramas en Bronze")
        res = {int(n): autonomia(pd.to_datetime(g["timestamp"], unit="s", utc=True), g["bateria_mv"], a.corte_mv)
               for n, g in df.groupby("node_id")}
    print(json.dumps(res, indent=1, ensure_ascii=False))
    C.SITIO_DIR.mkdir(parents=True, exist_ok=True)
    (C.SITIO_DIR / "energia.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
