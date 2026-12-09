"""Demo del pronóstico de borde sin base de datos ni red: toma la tabla de entrenamiento del paquete, busca el momento
en que cada crecida simulada cruza el ROJO y pronostica desde un rato antes (60 min por defecto), con el backend que
haya (Ascend, CPU MindSpore Lite o numpy). Usa el modelo guardado, que entrenó con estas mismas filas: es una demo de
la inferencia, no una medida de acierto (esa es la validación anidada de central/modelo_borde.py --anidada).

  python -m herramientas.demo_borde                 # backend automático
  python -m herramientas.demo_borde --backend numpy --antes 30
"""
import argparse
from pathlib import Path

import pandas as pd

import config as C
from gateway.inferencia_borde import cargar_pronosticador

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "paquete" / "datos" / "borde_export" / "borde_entrenamiento.parquet"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--backend", choices=("ascend", "cpu-mslite", "numpy"), default=None)
    ap.add_argument("--antes", type=int, default=60, help="minutos antes del cruce del rojo (por defecto 60)")
    ap.add_argument("--datos", default=str(DATOS))
    a = ap.parse_args()
    p = cargar_pronosticador(a.backend)
    if p is None:
        print("No hay modelo de borde en datos/modelos/borde: ejecuta el instalador o copia paquete/datos/modelos.")
        return 1
    df = pd.read_parquet(a.datos).sort_values(["bloque", "node_id", "ts"]).reset_index(drop=True)
    rojo = C.ALERTA["rojo"]["nivel_cm"]
    # una crecida = el primer cruce del rojo de cada sensor (node_id) en cada bloque de evento
    cruces = df[df["nivel_cm"] >= rojo].groupby(["bloque", "node_id"]).head(1).index
    if not len(cruces):
        print("La tabla no tiene crecidas que crucen el rojo.")
        return 1
    print(f"Backend: {p.backend} · ROJO = {rojo} cm · pronóstico {a.antes} min antes de que cada crecida cruce el rojo")
    avisadas = 0
    for n, i in enumerate(cruces, 1):
        bloque = df[(df["bloque"] == df.loc[i, "bloque"]) & (df["node_id"] == df.loc[i, "node_id"])
                    & (df["ts"] <= df.loc[i, "ts"] - pd.Timedelta(minutes=a.antes))]
        if bloque.empty:
            print(f"  crecida {n}: el bloque empieza menos de {a.antes} min antes del rojo")
            continue
        v = bloque.iloc[-1].to_dict()
        v["_nivel_sitio"] = v["nivel_cm"]
        r = p.pronosticar_x(v)
        avisadas += r["rojo"]
        pred = ", ".join(f"+{h['horizonte_min']} min {h['nivel_pred_cm']:.0f} cm" for h in r["horizontes"])
        print(f"  crecida {n} (sensor {df.loc[i, 'node_id']}, {df.loc[i, 'ts']:%Y-%m-%d %H:%M}): ahora {v['nivel_cm']:.0f} cm → {pred} · "
              f"{'AVISO ROJO a ' + str(r['horizonte_min']) + ' min' if r['rojo'] else 'sin aviso'} ({r['ms']} ms)")
        if r["rojo"] and r.get("explicacion"):
            print(f"      {r['explicacion'].get('texto', '')}")
    print(f"Avisadas {a.antes} min antes: {avisadas} de {len(cruces)} (crecidas simuladas; ver REPRODUCE_EN.md)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
