"""Clima real en vivo desde CEAZA-Met para el modo 1:1 de la simulación.

Cada CONSULTA_MIN minutos pide al servicio público de CEAZA-Met (www.ceazamet.cl, el mismo de
herramientas/descarga_ceaza.py) la lluvia horaria de las últimas 72 h, y la temperatura y humedad del aire, de las
estaciones más cercanas a la quebrada piloto. Con esa lluvia real el modelo hidrológico calcula el nivel de la quebrada
que miden los sensores simulados. Las estaciones publican cada hora; lo que viene después de la última lectura se
supone sin lluvia hasta la próxima consulta.

Sin Internet o si el servicio no responde, se sigue con la última lectura buena y la app lo avisa.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import timedelta, timezone

import numpy as np
import pandas as pd

import config as C

WS = "http://www.ceazamet.cl/ws/pop_ws.php"
TZ_CEAZA = timezone(timedelta(hours=-4))           # el servicio entrega la hora en GMT-4
CONSULTA_MIN = 10
ESTACIONES_MAX = 2
RADIO_KM = 20
UA = {"User-Agent": "edgeiot-tesis-inacap/1.0 (investigacion academica)"}


def _get(params: dict, timeout: float = 30) -> str:
    req = urllib.request.Request(WS + "?" + urllib.parse.urlencode(params, safe=",:"), headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        txt = r.read().decode("utf-8", "replace")
    if not txt.startswith("#"):
        raise ValueError("respuesta inesperada de CEAZA-Met")
    return txt


def _filas(txt: str) -> list[list[str]]:
    return [l.split(",") for l in txt.splitlines() if l.strip() and not l.startswith("#")]


def estaciones_cercanas() -> list[dict]:
    """Estaciones CEAZA-Met a ≤ RADIO_KM del piloto (geo/sitio.json), de la más cercana a la más lejana."""
    try:
        s = json.loads((C.GEO / "sitio.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    est = [e for e in s.get("estaciones_ceaza", []) if e.get("d_piloto_km", 999) <= RADIO_KM]
    return sorted(est, key=lambda e: e["d_piloto_km"])


def _sensores(cod: str) -> dict[str, str]:
    """{'lluvia'|'temp'|'humedad': código del sensor} de una estación."""
    out = {}
    for f in _filas(_get({"fn": "GetListaSensores", "p_cod": "ceazamet", "e_cod": cod})):
        if len(f) < 3:
            continue
        if f[2] == "Precipitación" and "lluvia" not in out:
            out["lluvia"] = f[1]
        elif f[2] == "Temperatura del Aire" and "temp" not in out:
            out["temp"] = f[1]
        elif f[2] == "Humedad Relativa" and "humedad" not in out:
            out["humedad"] = f[1]
    return out


_DIAS: dict[tuple[str, str], list] = {}      # días completos ya leídos (no cambian): (sensor, día) → filas


def _dia(s_cod: str, dia, hoy) -> list[list[str]]:
    """Filas horarias de un día. El servicio entrega como máximo 24 filas por consulta: se pide día por día."""
    clave = (s_cod, dia.isoformat())
    if clave in _DIAS:
        return _DIAS[clave]
    f = _filas(_get({"fn": "GetSerieSensor", "p_cod": "ceazamet", "s_cod": s_cod, "fecha_inicio": dia.isoformat(),
                     "fecha_fin": dia.isoformat(), "interv": "hora"}))
    if dia < hoy:
        _DIAS[clave] = f
    return f


def _serie(s_cod: str, desde: pd.Timestamp, hasta: pd.Timestamp) -> pd.Series:
    d0, d1 = desde.tz_convert(TZ_CEAZA).date(), hasta.tz_convert(TZ_CEAZA).date()
    filas = []
    for k in range((d1 - d0).days + 1):
        filas += _dia(s_cod, d0 + timedelta(days=k), d1)
    ts, v = [], []
    for f in filas:
        try:
            t, x = pd.Timestamp(f[1][:16]).tz_localize(TZ_CEAZA).tz_convert("UTC"), float(f[3])
            ts.append(t)
            v.append(x)
        except (ValueError, IndexError):
            continue
    return pd.Series(v, index=pd.DatetimeIndex(ts, tz="UTC"), dtype=float).sort_index()


def leer(ahora: pd.Timestamp | None = None, horas: int = 72) -> dict:
    """Lluvia horaria (media de las estaciones con dato), temperatura y humedad recientes. Lanza si no hay red."""
    ahora = (ahora or pd.Timestamp.now(tz="UTC")).floor("min")
    desde = (ahora - pd.Timedelta(hours=horas)).floor("h")
    lluvias, temp, hum, usadas = [], None, None, []
    for e in estaciones_cercanas():
        if len(usadas) >= ESTACIONES_MAX:
            break
        try:
            sen = _sensores(e["codigo"])
            if "lluvia" not in sen:
                continue
            s = _serie(sen["lluvia"], desde, ahora)
            if s.empty:
                continue
            lluvias.append(s.rename(e["codigo"]))
            if temp is None and "temp" in sen:
                t = _serie(sen["temp"], ahora - pd.Timedelta(hours=6), ahora)
                temp = float(t.iloc[-1]) if not t.empty else None
            if hum is None and "humedad" in sen:
                h = _serie(sen["humedad"], ahora - pd.Timedelta(hours=6), ahora)
                hum = float(h.iloc[-1]) if not h.empty else None
            usadas.append({"codigo": e["codigo"], "nombre": e["nombre"], "km": e["d_piloto_km"],
                           "ultima": s.index[-1].isoformat()})
        except Exception:                                  # noqa: BLE001 — una estación caída no detiene las otras
            continue
    if not lluvias:
        raise ConnectionError("CEAZA-Met no entregó lluvia de ninguna estación cercana")
    idx = pd.date_range(desde, ahora.floor("h"), freq="h", tz="UTC")
    lluvia = pd.concat(lluvias, axis=1).reindex(idx).mean(axis=1).fillna(0.0)
    ultima = max(pd.Timestamp(u["ultima"]) for u in usadas)
    return {"lluvia": lluvia, "temp_c": temp, "humedad_pct": hum, "estaciones": usadas, "ultima": ultima.isoformat(),
            "consultado": time.time(), "mm_ultima_hora": round(float(lluvia.iloc[-1]), 1),
            "mm_24h": round(float(lluvia.iloc[-24:].sum()), 1), "mm_72h": round(float(lluvia.sum()), 1)}


def a_colocadas(lluvia: pd.Series) -> list[dict]:
    return [] if lluvia.empty else [{"inicio": lluvia.index[0], "mm_h": np.asarray(lluvia.to_numpy(), dtype=float)}]


def resumen_publico(d: dict) -> dict:
    """Lo que la app muestra (sin la serie completa)."""
    return {k: d[k] for k in ("temp_c", "humedad_pct", "estaciones", "ultima", "consultado", "mm_ultima_hora", "mm_24h",
                              "mm_72h") if k in d}
