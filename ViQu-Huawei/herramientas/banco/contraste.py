"""Contraste del sensor de nivel con la regla limnimétrica (verdad de terreno). Falencias A3 y D2.

Entradas (CSV con encabezado):
  --sensor   ts_utc, nivel_cm          (p. ej. el CSV de herramientas.banco.radar, o una exportación de la Gold)
  --manual   ts_utc, nivel_cm          (lecturas de la regla, anotadas con la hora del teléfono sincronizada)
Cada lectura manual se empareja con la mediana del sensor en ±tolerancia segundos.

    python -m herramientas.banco.contraste --sensor datos/sitio/radar_x.csv --manual datos/sitio/regla.csv

Informa sesgo, MAE, RMSE, error máximo y % de lecturas dentro de ±1 y ±2 cm, y guarda el resultado en
datos/sitio/contraste_<sensor>.json. Criterio de aceptación propuesto (docs/TERRENO.md §3): |sesgo| ≤ 1 cm y
RMSE ≤ 2 cm en agua quieta; se informa aparte con agua en movimiento. Referencia: Pereira et al. (2022), Mydlarz et al.
(2024), ISO 4373.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

import config as C


def emparejar(sensor: pd.DataFrame, manual: pd.DataFrame, tolerancia_s: float = 60) -> pd.DataFrame:
    s = sensor.assign(ts=pd.to_datetime(sensor["ts_utc"], utc=True)).dropna(subset=["nivel_cm"]).sort_values("ts")
    filas = []
    for r in manual.itertuples():
        t = pd.Timestamp(r.ts_utc)
        t = t.tz_localize("UTC") if t.tzinfo is None else t
        v = s[(s["ts"] - t).abs() <= pd.Timedelta(seconds=tolerancia_s)]["nivel_cm"]
        if len(v):
            filas.append({"ts": t, "manual_cm": float(r.nivel_cm), "sensor_cm": float(v.median()), "n": len(v)})
    return pd.DataFrame(filas)


def resumen(p: pd.DataFrame) -> dict:
    e = p["sensor_cm"] - p["manual_cm"]
    return {"pares": int(len(p)), "sesgo_cm": float(e.mean()), "MAE_cm": float(e.abs().mean()),
            "RMSE_cm": float(np.sqrt((e ** 2).mean())), "error_max_cm": float(e.abs().max()),
            "dentro_1cm_pct": float(100 * (e.abs() <= 1).mean()), "dentro_2cm_pct": float(100 * (e.abs() <= 2).mean()),
            "acepta": bool(abs(e.mean()) <= 1 and np.sqrt((e ** 2).mean()) <= 2)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sensor", required=True)
    ap.add_argument("--manual", required=True)
    ap.add_argument("--tolerancia-s", type=float, default=60)
    a = ap.parse_args()
    p = emparejar(pd.read_csv(a.sensor), pd.read_csv(a.manual), a.tolerancia_s)
    if p.empty:
        raise SystemExit("ninguna lectura manual coincide en el tiempo con el sensor (revisar husos horarios)")
    r = resumen(p)
    print(json.dumps(r, indent=1, ensure_ascii=False))
    C.SITIO_DIR.mkdir(parents=True, exist_ok=True)
    (C.SITIO_DIR / f"contraste_{pd.Timestamp.now(tz='UTC'):%Y%m%dT%H%M}.json").write_text(
        json.dumps(r | {"sensor": a.sensor, "manual": a.manual}, indent=1, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
