"""Escenarios grabados del modo demostración (ferias): normal, intermedio y catastrófico, 30 s cada uno.

Toma tres ventanas de 12 h de la historia que ya procesó la central (gold_serie_5min) con las predicciones fuera de
pliegue del modelo vigente (gold_predicciones_hist): son las salidas reales del sistema, no un dibujo. El modo
demostración (visualizacion/demo.py) las reproduce en la Sala de decisión sin depender de procesos en vivo, así que
no puede caerse en una feria.

  python -m simulacion.demo        # después de central.pipeline historia; escribe demo/

Cada escenario: <clave>_serie.parquet (ts, node_id, alerta, nivel_cm, subida_15min_cm, lluvia_1h_mm),
<clave>_prevision.parquet (ts, node_id, horizonte_min, nivel_pred_cm, alerta_roja) y escenarios.json con su
descripción y origen.
"""
from __future__ import annotations

import json

import pandas as pd

import config as C
from comun import almacen

SALIDA = C.RAIZ / "demo"
VENTANA_H, ANTES_H = 12, 8                  # 12 h por escenario; el pico queda a las 8 h
ESCENARIOS = {
    "normal": ("Normal", "Lluvia débil: la quebrada sube unos centímetros y vuelve. Nada que hacer."),
    "intermedio": ("Intermedio", "Lluvia moderada: la quebrada pasa a atención. El equipo de turno vigila."),
    "catastrofico": ("Catastrófico", "Tormenta intensa con aluvión: peligro en la quebrada. Se informa al COGRID."),
}


def _historia() -> tuple[pd.DataFrame, pd.DataFrame]:
    from simulacion.control import fin_historia
    fin = fin_historia()
    serie = almacen.consultar("SELECT ts, node_id, alerta, nivel_cm, subida_15min_cm, lluvia_1h_mm FROM gold_serie_5min"
                              + (" WHERE ts <= ?" if fin is not None else ""), [fin] if fin is not None else [])
    # predicciones del entrenamiento más reciente (coinciden con la historia que hay en la base), de su versión
    # archivada en el registro de modelos; si no hay registro, la tabla de la base
    vers = sorted((C.MODELOS / "versiones").glob("*/tablas/gold_predicciones_hist.parquet"))
    if vers:
        prev = pd.read_parquet(vers[-1])[["ts", "node_id", "horizonte_min", "nivel_pred_cm", "alerta_roja"]]
        version = vers[-1].parents[1].name
    else:
        prev = almacen.consultar("SELECT ts, node_id, horizonte_min, nivel_pred_cm, alerta_roja FROM gold_predicciones_hist")
        version = None
    for d in (serie, prev):
        d["ts"] = pd.to_datetime(d["ts"], utc=True)
    prev.attrs["version"] = version
    return serie, prev


def elegir(serie: pd.DataFrame) -> dict[str, pd.Timestamp]:
    """Pico de cada escenario según el peor estado de la red en ventanas de 12 h."""
    s = serie.copy()
    s["estado"] = s["alerta"].fillna("VERDE").str.upper().str.split("|").str[0]
    s["ventana"] = s["ts"].dt.floor(f"{VENTANA_H}h")
    g = s.groupby("ventana").agg(nivel=("nivel_cm", "max"), lluvia=("lluvia_1h_mm", "max"),
                                 rojo=("estado", lambda e: (e == "ROJO").any()),
                                 amarillo=("estado", lambda e: (e == "AMARILLO").any()))
    picos = {}
    cat = g[g["rojo"]]
    if not cat.empty:
        picos["catastrofico"] = cat["nivel"].idxmax()
    inter = g[g["amarillo"] & ~g["rojo"]]
    if not inter.empty:
        picos["intermedio"] = inter["lluvia"].idxmax()
    norm = g[~g["amarillo"] & ~g["rojo"] & (g["lluvia"] > 0)]
    if norm.empty:
        norm = g[~g["amarillo"] & ~g["rojo"]]
    if not norm.empty:
        picos["normal"] = norm["lluvia"].idxmax()
    out = {}
    for k, v in picos.items():                       # el instante del nivel máximo dentro de la ventana elegida
        w = s[s["ventana"] == v]
        out[k] = w.loc[w["nivel_cm"].idxmax(), "ts"]
    return out


def generar() -> dict:
    serie, prev = _historia()
    if serie.empty:
        raise SystemExit("Falta la historia en la base: correr antes python -m central.pipeline historia")
    SALIDA.mkdir(parents=True, exist_ok=True)
    meta = {}
    for clave, pico in elegir(serie).items():
        ini, fin = pico - pd.Timedelta(hours=ANTES_H), pico + pd.Timedelta(hours=VENTANA_H - ANTES_H)
        s = serie[(serie["ts"] >= ini) & (serie["ts"] < fin)].sort_values(["ts", "node_id"])
        p = prev[(prev["ts"] >= ini) & (prev["ts"] < fin)].sort_values(["ts", "node_id", "horizonte_min"])
        s.to_parquet(SALIDA / f"{clave}_serie.parquet", index=False)
        p.to_parquet(SALIDA / f"{clave}_prevision.parquet", index=False)
        nombre, texto = ESCENARIOS[clave]
        meta[clave] = {"nombre": nombre, "texto": texto, "inicio": ini.isoformat(), "fin": fin.isoformat(),
                       "nivel_max_cm": round(float(s["nivel_cm"].max()), 1), "pasos": int(s["ts"].nunique()),
                       "origen": "Historia de entrenamiento: nivel simulado (simulacion/hidrologia.py) con lluvia "
                                 "sintética o real de CEAZA-Met, procesada por la central; previsión = predicción "
                                 "fuera de pliegue del modelo" + (f" (versión {prev.attrs['version']})"
                                                                   if prev.attrs.get("version") else "") + "."}
    (SALIDA / "escenarios.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


if __name__ == "__main__":
    for k, v in generar().items():
        print(f"✓ {k}: {v['inicio'][:16]} → {v['fin'][:16]} · nivel máx. {v['nivel_max_cm']} cm · {v['pasos']} pasos")
