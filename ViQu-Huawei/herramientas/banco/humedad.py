"""Calibración gravimétrica del sensor capacitivo SEN0193 (falencia S6 / C7; Nagahage et al., 2019; Placidi et al., 2020).

Procedimiento (docs/TERRENO.md §4): para 3–5 muestras de suelo del sitio con humedades distintas, se anota la lectura
cruda del sensor (cuentas del ADS1115 o mV) y se saca la muestra con un cilindro de volumen conocido, se pesa húmeda,
se seca 24 h a 105 °C y se pesa seca:  θv = (masa húmeda − masa seca) / (densidad del agua × volumen).

CSV de entrada: lectura, masa_humeda_g, masa_seca_g, volumen_cm3
    python -m herramientas.banco.humedad --csv datos/sitio/humedad_n01.csv --nodo 1

Ajusta θv = a + b·lectura (+ c·lectura² si hay ≥ 5 muestras y mejora) y guarda datos/sitio/humedad_n<nodo>.json.
La humedad de saturación (config.SUELO) puede ajustarse con la porosidad medida: φ = 1 − densidad aparente / 2,65.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

import config as C


def theta_v(masa_humeda_g, masa_seca_g, volumen_cm3) -> np.ndarray:
    return (np.asarray(masa_humeda_g, float) - np.asarray(masa_seca_g, float)) / np.asarray(volumen_cm3, float)


def calibrar(d: pd.DataFrame) -> dict:
    th = 100 * theta_v(d["masa_humeda_g"], d["masa_seca_g"], d["volumen_cm3"])     # %
    x = d["lectura"].to_numpy(float)
    if len(x) < 3:
        raise ValueError("hacen falta al menos 3 muestras")
    grado = 2 if len(x) >= 5 else 1
    coef = np.polyfit(x, th, grado)
    pred = np.polyval(coef, x)
    if grado == 2:                                   # cuadrática solo si mejora claramente a la recta
        lin = np.polyfit(x, th, 1)
        if np.sqrt(np.mean((np.polyval(lin, x) - th) ** 2)) <= 1.1 * np.sqrt(np.mean((pred - th) ** 2)):
            coef, grado, pred = lin, 1, np.polyval(lin, x)
    dens_ap = d["masa_seca_g"].to_numpy(float) / d["volumen_cm3"].to_numpy(float)
    return {"grado": grado, "coeficientes_mayor_a_menor": [float(c) for c in coef],
            "RMSE_pct": float(np.sqrt(np.mean((pred - th) ** 2))), "muestras": int(len(x)),
            "theta_v_pct": [round(float(t), 2) for t in th],
            "porosidad_estimada_pct": round(float(100 * (1 - dens_ap.mean() / 2.65)), 1)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--nodo", type=int, required=True)
    a = ap.parse_args()
    r = calibrar(pd.read_csv(a.csv))
    print(json.dumps(r, indent=1, ensure_ascii=False))
    C.SITIO_DIR.mkdir(parents=True, exist_ok=True)
    (C.SITIO_DIR / f"humedad_n{a.nodo:02d}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
