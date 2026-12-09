"""Umbrales del semáforo a partir de la sección real del cauce (falencia B4: 40/80 cm no salen del sitio).

Práctica de los sistemas operativos (Badoux et al., 2009; Intrieri et al., 2012): el rojo es el nivel al que el agua
alcanza lo que hay que proteger, medido desde el lecho bajo el sensor. Con el levantamiento topográfico de la sección
de cada sensor (huincha y nivel, o GNSS) se calcula:
  rojo     = cota del punto de daño (ruta D-201, viviendas, badén) − cota del lecho bajo el sensor − margen
  amarillo = fracción (50 % por omisión) del rojo, o la cota de borde lleno si se entrega

CSV de la sección (una por sensor): x_m, cota_m   (puntos de una orilla a otra; el mínimo es el lecho)
    python -m herramientas.umbrales_sitio --nodo 3 --seccion datos/sitio/seccion_n03.csv --cota-dano 112.40
    python -m herramientas.umbrales_sitio --nodo 3 --seccion ... --cota-dano ... --escribir

Con --escribir guarda datos/sitio/umbrales.json, que config.py aplica al arrancar (config.FUENTE_UMBRALES lo informa
en la API y en el visualizador). Los umbrales son por sitio: si los sensores tienen secciones distintas, se usa el
más conservador (el menor rojo) hasta que el semáforo admita umbrales por nodo.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import pandas as pd

import config as C


def niveles(seccion: pd.DataFrame, cota_dano_m: float, margen_cm: float = 10.0, fraccion_amarillo: float = 0.5,
            cota_borde_lleno_m: float | None = None) -> dict:
    lecho = float(seccion["cota_m"].min())
    rojo = round((cota_dano_m - lecho) * 100 - margen_cm, 1)
    if rojo <= 0:
        raise ValueError("la cota de daño está bajo el lecho: revisar el levantamiento")
    amarillo = round((cota_borde_lleno_m - lecho) * 100, 1) if cota_borde_lleno_m is not None else round(rojo * fraccion_amarillo, 1)
    return {"lecho_m": lecho, "rojo_cm": rojo, "amarillo_cm": min(amarillo, rojo - 5)}


def actualizar(cambios: dict, fuente: str) -> dict:
    """Mezcla `cambios` en datos/sitio/umbrales.json (alerta/vibración por estado) y registra la fuente."""
    try:
        u = json.loads(C.UMBRALES_SITIO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        u = {}
    for grupo, por_estado in cambios.items():
        for estado, valores in por_estado.items():
            u.setdefault(grupo, {}).setdefault(estado, {}).update(valores)
    fuentes = [f for f in str(u.get("fuente", "")).split(" · ") if f] + [fuente]
    u["fuente"] = " · ".join(dict.fromkeys(fuentes))
    u["actualizado"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    C.SITIO_DIR.mkdir(parents=True, exist_ok=True)
    C.UMBRALES_SITIO.write_text(json.dumps(u, indent=1, ensure_ascii=False), "utf-8")
    return u


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nodo", type=int, required=True)
    ap.add_argument("--seccion", required=True)
    ap.add_argument("--cota-dano", type=float, required=True, help="cota del punto a proteger [m]")
    ap.add_argument("--cota-borde-lleno", type=float)
    ap.add_argument("--margen-cm", type=float, default=10.0)
    ap.add_argument("--escribir", action="store_true")
    a = ap.parse_args()
    r = niveles(pd.read_csv(a.seccion), a.cota_dano, a.margen_cm, cota_borde_lleno_m=a.cota_borde_lleno)
    print(json.dumps(r, indent=1))
    if a.escribir:
        actual = C.ALERTA["rojo"]["nivel_cm"]
        if C.UMBRALES_SITIO.exists() and r["rojo_cm"] > actual:
            print(f"se conserva el rojo más conservador ({actual} cm) de otro sensor")
            r["rojo_cm"], r["amarillo_cm"] = actual, min(r["amarillo_cm"], C.ALERTA["amarillo"]["nivel_cm"])
        actualizar({"alerta": {"amarillo": {"nivel_cm": r["amarillo_cm"]}, "rojo": {"nivel_cm": r["rojo_cm"]}}},
                   f"sección del cauce bajo N{a.nodo:02d} ({a.seccion}), cota de daño {a.cota_dano} m")
        print(f"→ {C.UMBRALES_SITIO}")


if __name__ == "__main__":
    main()
