"""Capas GeoJSON del mapa del visualizador (geometría estática; el estado viaja aparte por /estado).

Capas (FeatureCollection, coordenadas [lon, lat]):
  cuencas        contorno de la cuenca de la quebrada (y las vecinas, como contexto)
  subcuencas     área aportante aguas arriba de cada sensor
  cauce          cauce principal (trazado OSM con km desde la desembocadura y cota GLO-30)
  bajadas        afluentes y bajadas de cerro de la red calculada (orden de Strahler 1–4) dentro de la cuenca
  rio            río principal (Elqui) como referencia
  estaciones     sensores, repetidores y gateway de ViQu (+ la central)
  enlaces        saltos LoRa planificados (margen y si se usan)
  ceaza          estaciones CEAZA-Met cercanas (referencia de lluvia)
  impacto        puntos de impacto de OSM (poblados, vados, puentes, caminos, industria, obras de agua)
"""
from __future__ import annotations

import hashlib
import json
import math
from functools import lru_cache

from central import geo, oro


def _fc(features: list[dict]) -> dict:
    return {"type": "FeatureCollection", "features": features}


def _f(geom: dict, props: dict, fid=None) -> dict:
    d = {"type": "Feature", "geometry": geom, "properties": props}
    if fid is not None:
        d["id"] = fid
    return d


def _cerrar(anillo: list) -> list:
    return anillo if anillo and anillo[0] == anillo[-1] else [*anillo, anillo[0]]


def _dentro(lon: float, lat: float, anillo: list) -> bool:
    """Punto en polígono (rayos)."""
    d = False
    j = len(anillo) - 1
    for i in range(len(anillo)):
        xi, yi = anillo[i][0], anillo[i][1]
        xj, yj = anillo[j][0], anillo[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi:
            d = not d
        j = i
    return d


def _estacion_de(lon: float, lat: float, subs: list[dict]) -> int | None:
    """Sensor que «ve» ese punto: el de la subcuenca más chica que lo contiene (el más cercano aguas abajo)."""
    cand = [s for s in subs if _dentro(lon, lat, s["contorno"])]
    return min(cand, key=lambda s: s["area_km2"])["id"] if cand else None


def _km(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


@lru_cache(maxsize=8)
def _capas(qid: str) -> dict | None:
    q = oro.quebrada(qid)
    if not q:
        return None
    s, h, r = geo.sitio(), geo.hidro(), geo.red()
    cuenca = next((c for c in h.get("cuencas", []) if c["nombre"] == q["nombre"]), None)
    cid = cuenca["id"] if cuenca else None

    cuencas = [_f({"type": "Polygon", "coordinates": [_cerrar(c["contorno"])]},
                  {"id": c["id"], "nombre": c["nombre"], "area_km2": c["area_km2"], "tc_min": c["tc_min"],
                   "melton": c["melton"], "tipo_evento": c["tipo_evento"], "principal": c["id"] == cid}, c["id"])
               for c in h.get("cuencas", [])]
    sub = [_f({"type": "Polygon", "coordinates": [_cerrar(x["contorno"])]},
              {"node_id": x["id"], "nombre": x["nombre"], "area_km2": x["area_km2"], "tc_min": x["tc_min"]}, x["id"])
           for x in h.get("subcuencas", []) if x.get("quebrada") == q["nombre"]]
    cauce_pts = s.get("quebrada", {}).get("cauce", []) if s.get("quebrada", {}).get("nombre") == q["nombre"] else []
    cauce = [_f({"type": "LineString", "coordinates": [[p["lon"], p["lat"]] for p in cauce_pts]},
                {"nombre": q["nombre"], "largo_km": q["largo_km"]})] if cauce_pts else []
    # tramos del cauce coloreables por estado (cabecera / medio / descarga)
    sens = sorted((e for e in q["estaciones"] if e.get("km_desembocadura") is not None), key=lambda e: e["km_desembocadura"])
    subs = [x for x in h.get("subcuencas", []) if x.get("quebrada") == q["nombre"]]
    salida = sens[0]["id"] if sens else None              # el sensor más aguas abajo gobierna lo que no ve otro

    def _nodo_tramo(t):
        arriba = [e for e in sens if e["km_desembocadura"] >= t["km_hasta"] - 1e-6]
        return arriba[0]["id"] if arriba else (sens[-1]["id"] if sens else None)
    tramos = []
    for t in q["tramos"]:
        pts = [[p["lon"], p["lat"]] for p in cauce_pts if t["km_desde"] <= p["km"] <= t["km_hasta"]]
        if len(pts) > 1:
            tramos.append(_f({"type": "LineString", "coordinates": pts},
                             {"id": t["id"], "nombre": t["nombre"], "posicion": t["posicion"],
                              "node_id": _nodo_tramo(t)}))
    bajadas = []
    for i, c in enumerate(h.get("cauces", [])):
        if c["c"] != cid or c["rio"] or len(c["p"]) < 2:
            continue
        m = c["p"][len(c["p"]) // 2]
        bajadas.append(_f({"type": "LineString", "coordinates": c["p"]},
                          {"orden": c["o"], "area_km2": c["a"], "tipo": geo.ORDEN_TXT.get(c["o"], "afluente"),
                           "node_id": _estacion_de(m[0], m[1], subs) or salida}, i))
    rio = [_f({"type": "LineString", "coordinates": c["p"]}, {"nombre": h.get("rio_principal", "río")})
           for c in h.get("cauces", []) if c["rio"]]
    est = [_f({"type": "Point", "coordinates": [e["lon"], e["lat"]]},
              {"id": e["id"], "codigo": e["codigo"], "nombre": e["nombre"], "rol": e["rol"],
               "posicion": e.get("posicion"), "ilustrativo": e.get("ilustrativo", False)}, e["id"])
           for e in oro.estaciones()]
    if s.get("central"):
        c = s["central"]
        est.append(_f({"type": "Point", "coordinates": [c["lon"], c["lat"]]},
                      {"id": -1, "codigo": "SRV", "nombre": c["nombre"], "rol": "servidor"}, 10_000))
    eq = {int(k): v for k, v in s.get("equipos", {}).items()}
    enl = [_f({"type": "LineString", "coordinates": [[eq[e["a"]]["lon"], eq[e["a"]]["lat"]],
                                                     [eq[e["b"]]["lon"], eq[e["b"]]["lat"]]]},
              {"a": e["a"], "b": e["b"], "d_km": e["d_km"], "margen_db": e["margen_db"], "usado": bool(e.get("usado")),
               "cerrado": bool(e.get("cerrado"))})
           for e in r.get("enlaces", []) if e["a"] in eq and e["b"] in eq]
    centro = (sum(q["caja"][1::2]) / 2, sum(q["caja"][0::2]) / 2)
    ceaza = [_f({"type": "Point", "coordinates": [x["lon"], x["lat"]]},
                {"codigo": x["codigo"], "nombre": x["nombre"], "cota_m": x.get("cota_m"),
                 "ultima_lectura": x.get("ultima_lectura")})
             for x in s.get("estaciones_ceaza", []) if _km(centro, (x["lat"], x["lon"])) < 60]
    imp = [_f({"type": "Point", "coordinates": [p["lon"], p["lat"]]}, {**p}) for p in q["puntos_impacto"]]
    sombra = h.get("sombra", {})
    return {"quebrada_id": qid, "caja": q["caja"],
            "capas": {"cuencas": _fc(cuencas), "subcuencas": _fc(sub), "cauce": _fc(cauce), "tramos": _fc(tramos),
                      "bajadas": _fc(bajadas), "rio": _fc(rio), "estaciones": _fc(est), "enlaces": _fc(enl),
                      "ceaza": _fc(ceaza), "impacto": _fc(imp)},
            "sombra": {"url": "/api/v1/geo/sombra.png", "limites": sombra.get("limites")} if sombra else None,
            "fuentes": [*h.get("fuentes", []), "OpenStreetMap (ODbL): puntos de impacto"],
            "advertencia": h.get("advertencia")}


def capas(qid: str) -> dict | None:
    d = _capas(qid)
    if d is None:
        return None
    return {**d, "huella": hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]}
