"""Desfase MEDIDO de la crecida entre dos sensores de la misma quebrada y la celeridad de la onda que resulta.

    python -m herramientas.desfase                       # N01 (arriba) → N03 (abajo), con gold_serie_5min
    python -m herramientas.desfase --arriba 1 --abajo 3 --escribir

Por qué (piezas U14 y H4 de la lectura completa, 2026-12-05): los horizontes del modelo (15–120 min) se justificaban
con un tiempo de concentración de 15–60 min, pero los estudios en cuencas semiáridas midieron horas, y la propia
morfometría de ViQu da para N01 y N03 un Tc de ≈ 7 h (rango de 3 fórmulas: 6,7–16 h; herramientas/hidrografia.py).
Las fórmulas empíricas no son fiables aquí; lo que sí se puede medir es cuánto tarda la crecida en pasar de un sensor
al siguiente. Ese desfase:
  * calibra la celeridad de la onda (config.ONDA y el simulador, hoy un supuesto de 5 m/s) con que la app estima la llegada a los
    puntos de impacto aguas abajo;
  * es la anticipación que da el sensor de aguas arriba sobre el de aguas abajo: el horizonte mínimo útil del modelo.

Método: en cada episodio (alerta amarilla o roja en cualquiera de los dos, ±3 h), correlación cruzada de la SUBIDA del
nivel (diferencias de 5 min, solo las positivas) del sensor de arriba contra el de abajo, para desfases de 0 a 6 h. Un
episodio cuenta si la correlación del mejor desfase es ≥ 0,5. El desfase del sitio es la mediana de los episodios.

Con datos de simulación mide el simulador, no la quebrada: el resultado lleva su origen (config.MODO) y con --escribir
solo se guarda si es de terreno, salvo --forzar. El archivo datos/sitio/onda.json lo aplica config.py al arrancar.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import config as C

PASO_MIN = 5
MAX_DESFASE_MIN = 360
CORR_MIN = 0.5
MARGEN = pd.Timedelta(hours=3)


def desfase_min(arriba, abajo, paso_min: int = PASO_MIN, max_min: int = MAX_DESFASE_MIN) -> tuple[float | None, float]:
    """(desfase en minutos, correlación) entre la subida de dos series de nivel de igual paso. None si no hay subida."""
    a = np.clip(np.diff(np.nan_to_num(np.asarray(arriba, float))), 0, None)
    b = np.clip(np.diff(np.nan_to_num(np.asarray(abajo, float))), 0, None)
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    if n < 3 or a.std() == 0 or b.std() == 0:
        return None, 0.0
    mejor, corr = None, -1.0
    for k in range(0, min(max_min // paso_min, n - 2) + 1):
        x, y = a[:n - k], b[k:]
        if x.std() == 0 or y.std() == 0:
            continue
        c = float(np.corrcoef(x, y)[0, 1])
        if c > corr:
            mejor, corr = k * paso_min, c
    return (float(mejor) if mejor is not None else None), corr


def episodios(serie: pd.DataFrame, nodos: tuple[int, int]) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Intervalos con alerta amarilla o roja en alguno de los dos sensores, con ±3 h de margen, unidos si se tocan."""
    s = serie[serie["node_id"].isin(nodos) & serie["alerta"].isin(("AMARILLO", "ROJO"))]
    tramos = []
    for t in sorted(pd.to_datetime(s["ts"], utc=True)):
        if tramos and t - MARGEN <= tramos[-1][1]:
            tramos[-1][1] = t + MARGEN
        else:
            tramos.append([t - MARGEN, t + MARGEN])
    return [(a, b) for a, b in tramos]


def medir(serie: pd.DataFrame, arriba: int, abajo: int) -> dict:
    serie = serie.assign(ts=pd.to_datetime(serie["ts"], utc=True))
    piv = serie.pivot_table(index="ts", columns="node_id", values="nivel_cm").sort_index()
    if arriba not in piv or abajo not in piv:
        raise SystemExit(f"faltan datos de N{arriba:02d} o N{abajo:02d} en gold_serie_5min")
    piv = piv[[arriba, abajo]].resample(f"{PASO_MIN}min").last().interpolate(limit=3)
    filas = []
    for ini, fin in episodios(serie, (arriba, abajo)):
        tramo = piv.loc[ini:fin]
        d, c = desfase_min(tramo[arriba].to_numpy(), tramo[abajo].to_numpy())
        filas.append({"inicio": ini.isoformat(), "fin": fin.isoformat(), "desfase_min": d, "correlacion": round(c, 2),
                      "valido": d is not None and c >= CORR_MIN})
    validos = [f["desfase_min"] for f in filas if f["valido"]]
    km = abs(C.NODOS[arriba].get("km_desembocadura", 0) - C.NODOS[abajo].get("km_desembocadura", 0))
    med = float(np.median(validos)) if validos else None
    return {"arriba": arriba, "abajo": abajo, "km_cauce": round(km, 2), "episodios": filas, "n_validos": len(validos),
            "desfase_min": med, "desfase_p25_p75_min": [float(np.percentile(validos, 25)), float(np.percentile(validos, 75))]
            if validos else None,
            "celeridad_m_s": round(km * 1000 / (med * 60), 2) if med else None, "origen": C.MODO}


def escribir(r: dict, forzar: bool = False) -> None:
    if r["celeridad_m_s"] is None:
        raise SystemExit("sin episodios válidos: no se escribe nada")
    if r["origen"] != "terreno" and not forzar:
        raise SystemExit("los datos son de simulación (mide el simulador, no la quebrada): usar --forzar para guardarlo igual")
    C.SITIO_DIR.mkdir(parents=True, exist_ok=True)
    datos = {"celeridad_m_s": r["celeridad_m_s"], "desfase_min": r["desfase_min"], "km_cauce": r["km_cauce"],
             "n_episodios": r["n_validos"], "origen": r["origen"],
             "fuente": f"desfase medido N{r['arriba']:02d}→N{r['abajo']:02d} ({r['n_validos']} episodios, "
                       f"{datetime.now(timezone.utc):%Y-%m-%d}, herramientas/desfase.py)"}
    C.ONDA_SITIO.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print("escrito", C.ONDA_SITIO)


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--arriba", type=int, default=1)
    a.add_argument("--abajo", type=int, default=3)
    a.add_argument("--escribir", action="store_true")
    a.add_argument("--forzar", action="store_true")
    x = a.parse_args()
    from comun import almacen
    r = medir(almacen.consultar("SELECT ts, node_id, nivel_cm, alerta FROM gold_serie_5min"), x.arriba, x.abajo)
    for f in r["episodios"]:
        print(f"  {f['inicio'][:16]} · desfase {f['desfase_min']} min · r = {f['correlacion']}" + ("" if f["valido"] else " (descartado)"))
    print(f"N{x.arriba:02d}→N{x.abajo:02d}: {r['km_cauce']} km de cauce · {r['n_validos']} episodios válidos · "
          f"desfase mediano {r['desfase_min']} min (p25–p75 {r['desfase_p25_p75_min']}) · celeridad {r['celeridad_m_s']} m/s "
          f"· datos de {r['origen']}")
    if x.escribir:
        escribir(r, x.forzar)


if __name__ == "__main__":
    main()
