"""Prueba de ablación de variables del modelo (análisis de suficiencia, Investigacion/02_Variables §4).

Quita un grupo de variables a la vez (los «jugadores» de SHAP de central/modelo.py) y repite la validación anidada por
eventos con la misma regla de umbral. Si quitar un grupo no baja la precisión, la detección ni el CSI de la alerta roja
en más de `--tolerancia` puntos en ningún horizonte, el grupo sobra. Candidatos según la literatura: «Hora del día»
(ningún estudio la usa; las lluvias de Coquimbo son frontales) y los rezagos que repiten la subida.

    python -m herramientas.ablacion                         # todos los grupos, 15–60 min
    python -m herramientas.ablacion --grupos "Hora del día" --horizontes 15 30 60 120

Tarda (XGBoost × pliegues × grupos): usar --muestra para una prueba rápida. Escribe datos/modelos/ablacion.json. No
cambia el modelo vigente: la decisión de quitar variables la toma el equipo y se registra en docs/DATOS_MODELO.md.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

import config as C
from central import modelo as M
from central import validacion as V


def evaluar(df: pd.DataFrame, columnas: list[str], m: int, pliegues: int) -> dict:
    obj = f"obj_{m}min"
    d = df.dropna(subset=["nivel_cm", "nivel_lag60", obj]).reset_index(drop=True)
    rojo = ((d["nivel_cm"] + d[obj]) >= C.ALERTA["rojo"]["nivel_cm"]).to_numpy()
    v = M.validar_anidado(d[columnas], d[obj], d["nivel_cm"], rojo, d["bloque"], pliegues)
    a = V.metricas_clasificacion(rojo, v["nivel_proyectado"], v["alarma"])
    return {k: a[k] for k in ("precision", "deteccion_POD", "CSI", "pr_auc", "eventos")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--grupos", nargs="*", default=list(M.JUGADORES))
    ap.add_argument("--horizontes", nargs="*", type=int, default=[15, 30, 60])
    ap.add_argument("--pliegues", type=int, default=5)
    ap.add_argument("--muestra", type=float, default=1.0, help="fracción de bloques de eventos a usar (0–1)")
    ap.add_argument("--tolerancia", type=float, default=0.01)
    a = ap.parse_args()
    from comun import almacen
    df = M.preparar(almacen.consultar("SELECT * FROM gold_serie_5min"))
    if a.muestra < 1:
        b = df["bloque"].drop_duplicates().sample(frac=a.muestra, random_state=0)
        df = df[df["bloque"].isin(b)]
    resultado = {"base": {}, "sin": {}}
    for m in a.horizontes:
        resultado["base"][m] = evaluar(df, M.FEATURES, m, a.pliegues)
        print(f"{m:>3} min · todas las variables: {resultado['base'][m]}")
    for g in a.grupos:
        cols = [c for c in M.FEATURES if c not in M.JUGADORES[g]]
        resultado["sin"][g] = {}
        peor = 0.0
        for m in a.horizontes:
            r = evaluar(df, cols, m, a.pliegues)
            resultado["sin"][g][m] = r
            base = resultado["base"][m]
            caida = max(base[k] - r[k] for k in ("precision", "deteccion_POD", "CSI")
                        if base[k] == base[k] and r[k] == r[k])
            peor = max(peor, caida)
        resultado["sin"][g]["sobra"] = bool(peor <= a.tolerancia)
        print(f"sin «{g}»: caída máxima {100 * peor:.1f} puntos → {'SOBRA' if peor <= a.tolerancia else 'aporta'}")
    (C.MODELOS / "ablacion.json").write_text(json.dumps(resultado, indent=1, ensure_ascii=False, default=float), "utf-8")
    _ = np


if __name__ == "__main__":
    main()
