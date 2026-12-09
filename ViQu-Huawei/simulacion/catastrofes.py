"""Catástrofes documentadas que la simulación reproduce paso a paso (simulacion/catastrofes.json).

Por cada evento: la lluvia horaria REAL de CEAZA-Met cerca del lugar (vistas historico.lluvia_horaria_valida de la
base) y la cronología de lo que ocurrió, con sus fuentes. La simulación aplica esa lluvia a la quebrada piloto y, al
avanzar el reloj, la capa 1 muestra cada hito documentado a su hora (y puede pausar en cada uno).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ARCHIVO = Path(__file__).with_name("catastrofes.json")
ANTECEDENTE_H = 72            # horas antes del inicio que se simulan para que el suelo llegue cargado como estaba


@lru_cache(maxsize=1)
def _datos() -> dict:
    return json.loads(ARCHIVO.read_text(encoding="utf-8"))


def eventos() -> dict[str, dict]:
    return {e["id"]: e for e in _datos()["eventos"]}


def fuentes() -> dict[str, dict]:
    return _datos()["fuentes"]


def evento(eid: str) -> dict:
    e = eventos()[eid]
    return {**e, "inicio_ts": pd.Timestamp(e["inicio"]).tz_convert("UTC"), "fin_ts": pd.Timestamp(e["fin"]).tz_convert("UTC")}


def cronologia(eid: str) -> list[dict]:
    """Hitos con su instante (UTC) y las fuentes ya resueltas."""
    f = fuentes()
    return [{**h, "ts": pd.Timestamp(h["t"]).tz_convert("UTC"), "fuentes_det": [f[x] for x in h["fuentes"] if x in f]}
            for h in eventos()[eid]["cronologia"]]


def lluvia_horaria(eid: str) -> tuple[pd.Series, list[str]]:
    """(lluvia horaria media en mm de las estaciones cercanas, desde 72 h antes del inicio hasta el fin; estaciones
    usadas). Vacía si la base no tiene esas fechas."""
    from central.historico import km
    from comun import almacen
    e = evento(eid)
    desde, hasta = e["inicio_ts"] - pd.Timedelta(hours=ANTECEDENTE_H), e["fin_ts"]
    est = almacen.consultar("SELECT codigo, nombre, lat, lon FROM historico.estacion")
    est = est[km(est["lat"], est["lon"], e["lat"], e["lon"]) <= e.get("radio_km", 20)]
    if est.empty:
        return pd.Series(dtype=float), []
    h = almacen.consultar("SELECT codigo, ts, mm FROM historico.lluvia_horaria_valida WHERE ts >= ? AND ts <= ? "
                          "AND codigo = ANY(?)", [desde, hasta, list(est["codigo"])])
    if h.empty:
        return pd.Series(dtype=float), []
    serie = h.pivot_table(index="ts", columns="codigo", values="mm", aggfunc="sum").mean(axis=1)
    idx = pd.date_range(desde.floor("h"), hasta.floor("h"), freq="h", tz="UTC")
    serie = serie.reindex(idx).fillna(0.0)
    usadas = est[est["codigo"].isin(h["codigo"].unique())]["nombre"].tolist()
    return serie, usadas


def resumen_lluvia(serie: pd.Series, eid: str) -> dict:
    e = evento(eid)
    s = serie[(serie.index >= e["inicio_ts"]) & (serie.index <= e["fin_ts"])]
    if s.empty:
        return {"total_mm": 0.0, "max_mm_h": 0.0, "hora_max": None}
    return {"total_mm": round(float(s.sum()), 1), "max_mm_h": round(float(s.max()), 1), "hora_max": s.idxmax().isoformat()}


def a_colocadas(serie: pd.Series) -> list[dict]:
    """La serie horaria como 'colocada' para hidrologia.serie_lluvia_historica."""
    if serie.empty:
        return []
    return [{"inicio": serie.index[0], "mm_h": np.asarray(serie.to_numpy(), dtype=float)}]


def main() -> None:
    """Para los lanzadores en consola: python -m simulacion.catastrofes --listar | --id N"""
    import argparse
    ap = argparse.ArgumentParser(description="Catástrofes documentadas")
    ap.add_argument("--listar", action="store_true", help="lista numerada de los eventos")
    ap.add_argument("--id", help="id del evento número N de la lista (si no es un número válido, el 1)")
    a = ap.parse_args()
    evs = list(eventos().values())
    if a.id is not None:
        n = int(a.id) if a.id.strip().isdigit() else 1
        print(evs[min(max(n, 1), len(evs)) - 1]["id"])
    else:
        for k, e in enumerate(evs, 1):
            print(f"  {k}  {e['nombre']}")


if __name__ == "__main__":
    main()
