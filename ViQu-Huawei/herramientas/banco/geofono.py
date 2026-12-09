"""Umbrales del geófono a partir del ruido de fondo del sitio (supuesto U4: 40 / 250 µm/s sin medición).

Los umbrales de vibración publicados son propios de cada sitio y equipo (Abancó et al., 2014; Badoux et al., 2009): se
fijan sobre el ruido de fondo. Se registran 2–4 semanas de velocidad RMS en seco (tránsito de la ruta D-201, viento,
fauna) con el nodo en modo de registro, y se propone:
  amarillo = p99,9 del ruido × factor_amarillo (2 por omisión)
  rojo     = max(p99,99 × factor_rojo (5), 4 × amarillo)

    python -m herramientas.banco.geofono --csv datos/sitio/ruido_n01.csv          # columnas: ts_utc, vib_um_s
    python -m herramientas.banco.geofono --csv ... --escribir                      # actualiza datos/sitio/umbrales.json

Importante: el nodo compara la vibración en el firmware. Los valores nuevos deben copiarse también en
firmware/src/ConfigNodo.h (vib_amarillo_um_s, vib_rojo_um_s) y regrabar el nodo; el gateway solo los usa para el texto.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from herramientas.umbrales_sitio import actualizar


def proponer(vib_um_s, factor_amarillo: float = 2.0, factor_rojo: float = 5.0) -> dict:
    v = np.asarray(vib_um_s, float)
    v = v[~np.isnan(v)]
    if len(v) < 1000:
        raise ValueError(f"solo {len(v)} lecturas: registrar al menos 2 semanas antes de fijar umbrales")
    p999, p9999 = np.quantile(v, 0.999), np.quantile(v, 0.9999)
    amarillo = round(float(p999 * factor_amarillo), 1)
    rojo = round(float(max(p9999 * factor_rojo, 4 * amarillo)), 1)
    return {"lecturas": int(len(v)), "ruido_mediana_um_s": float(np.median(v)), "ruido_p999_um_s": float(p999),
            "ruido_p9999_um_s": float(p9999), "amarillo_um_s": amarillo, "rojo_um_s": rojo}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--escribir", action="store_true")
    a = ap.parse_args()
    r = proponer(pd.read_csv(a.csv)["vib_um_s"])
    print(json.dumps(r, indent=1, ensure_ascii=False))
    if a.escribir:
        actualizar({"vibracion": {"amarillo": {"vib_um_s": r["amarillo_um_s"]}, "rojo": {"vib_um_s": r["rojo_um_s"]}}},
                   f"ruido de fondo del geófono ({a.csv}, {r['lecturas']} lecturas)")
        print("→ copiar también a firmware/src/ConfigNodo.h y regrabar el nodo")


if __name__ == "__main__":
    main()
