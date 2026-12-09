"""Puntos de impacto de una quebrada desde OpenStreetMap (Overpass, © colaboradores de OSM, ODbL), y registro
multi-cuenca geo/quebradas.json que sirve la API del visualizador.

  python -m herramientas.impacto            # descarga (con caché en datos/geo/osm_impacto_<id>.json) y escribe geo/quebradas.json

Qué se considera punto de impacto (a lo largo del cauce, con su distancia al eje):
  * poblados (place=town/village/hamlet/locality/isolated_dwelling) a ≤ 1 km;
  * vados (ford) y puentes de caminos (highway + bridge) a ≤ 150 m: cruces del cauce;
  * caminos principales (trunk/primary/secondary/tertiary) a ≤ 150 m: el punto del camino más cercano al cauce;
  * zonas industriales (landuse=industrial) a ≤ 600 m;
  * obras de agua (man_made=water_works/pumping_station/water_tower, bocatomas) a ≤ 300 m;
  * escuelas y centros de salud a ≤ 600 m.
NUNCA se inventa un punto: si OSM no tiene nada, la lista queda vacía. Cada punto lleva su fuente (id de OSM).
La posición sobre el cauce es la del vértice más cercano del trazado de geo/sitio.json (km desde la desembocadura).
"""
from __future__ import annotations

import json
import math

import config as C
from central import geo
from herramientas.geografia import overpass

CACHE = C.DATOS / "geo"
SALIDA = C.GEO / "quebradas.json"

# Registro de quebradas. Por ahora solo el piloto (fase 1); las fases 2–4 se agregan al planificar su red.
QUEBRADAS = {
    "santa-gracia": {"nombre": "Quebrada Santa Gracia", "comuna": "La Serena", "region": "Coquimbo", "fase": 1,
                     # tramos por km desde la desembocadura (0): descarga hasta Islón (N03), medio hasta Valle Lambert
                     # (N01) y cabecera aguas arriba de la estación de cabecera
                     "tramos": [("descarga", "Descarga (hasta Islón)", 0.0, 3.1),
                                ("medio", "Tramo medio (Islón – Valle Lambert)", 3.1, 10.1),
                                ("cabecera", "Cabecera (aguas arriba de Valle Lambert)", 10.1, None)]},
}
TIPOS_LUGAR = "town|village|hamlet|locality|isolated_dwelling|suburb|neighbourhood"


def _dist_m(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def proyectar(lat: float, lon: float, cauce: list[dict]) -> tuple[float, float]:
    """(km desde la desembocadura, distancia al cauce en m) del vértice más cercano."""
    v = min(cauce, key=lambda p: _dist_m((lat, lon), (p["lat"], p["lon"])))
    return v["km"], _dist_m((lat, lon), (v["lat"], v["lon"]))


def _consulta(cauce: list[dict]) -> str:
    linea = ",".join(f"{p['lat']:.5f},{p['lon']:.5f}" for p in cauce[::2] + [cauce[-1]])
    return f"""[out:json][timeout:180];
(
  node(around:1000,{linea})[place~"^({TIPOS_LUGAR})$"];
  nwr(around:150,{linea})[ford];
  way(around:150,{linea})[highway][bridge];
  way(around:150,{linea})[highway~"^(trunk|primary|secondary|tertiary|motorway)$"];
  way(around:600,{linea})[landuse=industrial];
  nwr(around:300,{linea})[man_made~"^(water_works|pumping_station|water_tower)$"];
  nwr(around:300,{linea})[waterway=dam];
  nwr(around:600,{linea})[amenity~"^(school|hospital|clinic)$"];
);
out geom tags;"""


def _tipo(t: dict) -> str | None:
    if t.get("place"):
        return "poblado"
    if t.get("ford"):
        return "vado"
    if t.get("highway") and t.get("bridge"):
        return "puente"
    if t.get("highway"):
        return "camino"
    if t.get("landuse") == "industrial":
        return "industria"
    if t.get("man_made") or t.get("waterway") == "dam":
        return "bocatoma"
    if t.get("amenity"):
        return "infraestructura"
    return None


def _puntos(el: dict) -> list[tuple[float, float]]:
    if el["type"] == "node":
        return [(el["lat"], el["lon"])]
    if el.get("geometry"):
        return [(g["lat"], g["lon"]) for g in el["geometry"]]
    if el.get("center"):
        return [(el["center"]["lat"], el["center"]["lon"])]
    return []


def puntos_impacto(qid: str, cauce: list[dict]) -> list[dict]:
    ruta = CACHE / f"osm_impacto_{qid}.json"
    if ruta.exists():
        osm = json.loads(ruta.read_text(encoding="utf-8"))
    else:
        osm = overpass(_consulta(cauce))
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(osm), encoding="utf-8")
    vistos: dict[tuple, dict] = {}
    for el in osm.get("elements", []):
        t = el.get("tags", {})
        tipo = _tipo(t)
        pts = _puntos(el)
        if not tipo or not pts:
            continue
        # el punto del elemento más cercano al cauce (para un camino: donde lo cruza o se le acerca más)
        mejor = min(((p, *proyectar(p[0], p[1], cauce)) for p in pts), key=lambda x: x[2])
        (lat, lon), km_c, d = mejor
        nombre = t.get("name") or t.get("ref") or {"vado": "Vado sin nombre", "puente": "Puente sin nombre",
                                                    "camino": "Camino", "industria": "Zona industrial",
                                                    "bocatoma": "Obra de agua", "infraestructura": "Equipamiento",
                                                    "poblado": "Lugar poblado"}[tipo]
        if tipo == "camino" and d > 150:
            continue
        clave = (tipo, nombre, round(km_c))          # un camino con varios tramos cuenta una vez por km
        p = {"id": f"osm-{el['type'][0]}{el['id']}", "nombre": nombre, "tipo": tipo, "lat": round(lat, 6),
             "lon": round(lon, 6), "km_desembocadura": round(km_c, 2), "distancia_cauce_m": round(d),
             "fuente": f"OpenStreetMap {el['type']}/{el['id']} (ODbL)"}
        if clave not in vistos or d < vistos[clave]["distancia_cauce_m"]:
            vistos[clave] = p
    return sorted(vistos.values(), key=lambda p: p["km_desembocadura"])


def construir() -> dict:
    s = geo.sitio()
    h = geo.hidro()
    salida = {"generado": None, "fuentes": ["OpenStreetMap (Overpass, ODbL)", "geo/sitio.json", "geo/hidro.json"],
              "quebradas": []}
    from datetime import datetime, timezone
    salida["generado"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for qid, q in QUEBRADAS.items():
        cauce = s["quebrada"]["cauce"] if s["quebrada"]["nombre"] == q["nombre"] else []
        if not cauce:
            continue
        largo = s["quebrada"]["largo_km"]
        cuenca = next((c for c in h.get("cuencas", []) if c["nombre"] == q["nombre"]), {})
        lats = [p["lat"] for p in cauce]
        lons = [p["lon"] for p in cauce]
        salida["quebradas"].append({
            "id": qid, "nombre": q["nombre"], "comuna": q["comuna"], "region": q["region"], "fase": q["fase"],
            "largo_km": largo, "area_km2": cuenca.get("area_km2"), "tc_min": cuenca.get("tc_min"),
            "tc_rango_min": cuenca.get("tc_rango_min"),
            "melton": cuenca.get("melton"), "tipo_evento": cuenca.get("tipo_evento"),
            "caja": [min(lons), min(lats), max(lons), max(lats)],
            "tramos": [{"id": f"{qid}-{pos}", "nombre": n, "posicion": pos, "km_desde": a,
                        "km_hasta": largo if b is None else b} for pos, n, a, b in q["tramos"]],
            "puntos_impacto": puntos_impacto(qid, cauce),
        })
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    return salida


if __name__ == "__main__":
    r = construir()
    for q in r["quebradas"]:
        print(q["nombre"], "·", len(q["puntos_impacto"]), "puntos de impacto")
        for p in q["puntos_impacto"]:
            print(f"  km {p['km_desembocadura']:5.1f} · {p['tipo']:15s} · {p['nombre']} ({p['distancia_cauce_m']} m)")
