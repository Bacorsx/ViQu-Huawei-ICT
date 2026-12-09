"""Geometría versionada que sirve la API al visualizador (sin Streamlit): sitio, red planificada por fase,
red hidrográfica y subcuencas. Viene de herramientas/geografia.py, planificar_red.py e hidrografia.py → geo/."""
from __future__ import annotations

import json
from functools import lru_cache

import config as C

SITIO = C.GEO / "sitio.json"
HIDRO = C.GEO / "hidro.json"
ORDEN_TXT = {1: "afluente de ladera", 2: "afluente", 3: "quebrada secundaria", 4: "quebrada", 5: "quebrada mayor",
             6: "cauce principal"}


def _leer(ruta) -> dict:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


@lru_cache(maxsize=8)
def red(fase: str | None = None) -> dict:
    """Red planificada con el relieve real (geo/red_<fase>.json). Sin fase, la de config.FASE_RED."""
    return _leer(C.GEO / f"red_{fase or C.FASE_RED}.json")


@lru_cache(maxsize=4)
def sitio(fase: str | None = None) -> dict:
    """Geografía del sitio. Si hay red planificada, sus equipos y enlaces reemplazan a los del piloto anterior."""
    s = _leer(SITIO)
    r = red(fase)
    if s and r:
        s["equipos"] = {str(e["id"]): e for e in [*r["gateways"], *r["repetidores"], *r["sensores"]]}
        s["enlaces"] = r["enlaces"]
        s["cobertura"] = r["cobertura"]
        s["central"] = r["central"]
        s["fuentes"] = list(dict.fromkeys([*s.get("fuentes", []), *r.get("fuentes", [])]))
    return s


@lru_cache(maxsize=1)
def hidro() -> dict:
    """Red hidrográfica (geo/hidro.json): cuencas, subcuencas por sensor, cauces con orden de Strahler y sombreado."""
    return _leer(HIDRO)


def cuenca_de(nid: int) -> dict | None:
    """Subcuenca aguas arriba del sensor (área aportante, tiempo de concentración, Melton), si está calculada."""
    return next((x for x in hidro().get("subcuencas", []) if x["id"] == nid), None)


def etiqueta(nid: int) -> str:
    return "GW" if nid == 0 else f"GW{nid}" if nid >= 90 else f"N{nid:02d}"


@lru_cache(maxsize=8)
def resumen_fase(fase: str) -> dict:
    """Cuántos sensores, repetidores y gateways tiene la red planificada de la fase, y si todos tienen cobertura."""
    r = red(fase)
    if not r:
        return {}
    cob = [c for q in r["cobertura"].values() for c in q]
    return {"sensores": len(r["sensores"]), "repetidores": len(r["repetidores"]), "gateways": len(r["gateways"]),
            "quebradas": len(r["cobertura"]), "sin_cobertura": sum(not c["cubierto"] for c in cob),
            "privados": sum(1 for s in r["sensores"] if s.get("cliente", "publico") != "publico")}


def limpiar():
    """Tras cambiar de fase (simulacion.control.cambiar_fase)."""
    for f in (red, sitio, hidro, resumen_fase):
        f.cache_clear()
