"""Población expuesta y activos críticos por quebrada → geo/beneficio.json (Gestión → Beneficio).

  python -m herramientas.poblacion            # descarga (con caché) y calcula

Fuentes:
  * INE · Censo de Población y Vivienda 2024, cartografía censal en geoparquet de la Región de Coquimbo
    (bucket público del INE: Cartografia/GEOPARQUET/Cartografía_censo2024_R04.zip, publicado el 2025-12-15). Capas
    «Manzanas» (urbano) y «Entidades» (rural) con la población censada `n_per`. CRS SIRGAS 2000 (EPSG:4674, a
    efectos prácticos igual a WGS84).
  * OpenStreetMap (Overpass, ODbL): activos críticos a lo largo del cauce (educación, salud, industria, puentes,
    vados, rutas, obras de agua, subestaciones), con la misma consulta de herramientas/impacto.py ampliada.

Método (escritorio, a validar con los planes comunales y SENAPRED):
  * Franja de afectación = manzanas y entidades cuyo centroide queda a ≤ D metros del eje del cauce, para
    D ∈ {100, 300, 500, 1000} (el visualizador elige; 300 m por omisión).
  * Población de la cuenca = la que queda dentro del contorno de la cuenca (geo/hidro.json).
Ningún valor se inventa: si el censo no se puede descargar, la herramienta falla y lo dice.
"""
from __future__ import annotations

import io
import json
import math
import struct
import urllib.request
import zipfile
from datetime import datetime, timezone

import pyarrow.parquet as pq

import config as C
from central import geo
from herramientas import impacto

URL_CENSO = ("https://storage.googleapis.com/bktdescargascenso2024/Cartografia/GEOPARQUET/"
             "Cartograf%C3%ADa_censo2024_R04.zip")
ZIP = C.DATOS / "geo" / "censo" / "R04_geoparquet.zip"
SALIDA = C.GEO / "beneficio.json"
FRANJAS_M = (100, 300, 500, 1000)
# quebradas con geometría en geo/ (Santa Gracia = piloto, fase 1; las otras = fase 2 «Zona La Serena»)
QUEBRADAS = {
    "santa-gracia": ("Quebrada Santa Gracia", 1),
    "marquesa": ("Quebrada Marquesa", 2),
    "de-talca": ("Quebrada de Talca", 2),
    "el-arrayan": ("Quebrada El Arrayán", 2),
}
# activos críticos: clase → (pesos por omisión, editables en la app)
CLASES = {"educacion": 5, "salud": 5, "agua": 4, "energia": 4, "industria": 3, "puente": 3, "ruta": 2, "vado": 1}


# ------------------------------------------------------------------------------------------------- geometría
def _wkb_centroide(w: bytes) -> tuple[float, float] | None:
    """Centroide aproximado (promedio de vértices del anillo exterior del primer polígono) de un WKB
    Polygon/MultiPolygon, sin depender de shapely/GDAL."""
    try:
        o = "<" if w[0] == 1 else ">"
        tipo = struct.unpack_from(o + "I", w, 1)[0] % 1000
        i = 5
        if tipo == 6:                                              # MultiPolygon → primer polígono
            i += 4
            o = "<" if w[i] == 1 else ">"
            i += 5
        elif tipo != 3:
            return None
        nanillos = struct.unpack_from(o + "I", w, i)[0]
        i += 4
        if not nanillos:
            return None
        n = struct.unpack_from(o + "I", w, i)[0]
        i += 4
        xs = ys = 0.0
        for k in range(n):
            x, y = struct.unpack_from(o + "dd", w, i + 16 * k)
            xs += x
            ys += y
        return xs / n, ys / n                                      # (lon, lat)
    except (struct.error, IndexError, ZeroDivisionError):
        return None


def _dist_segmento_m(p, a, b) -> float:
    """Distancia (m) de p a un segmento a–b, en proyección local equirectangular. Puntos (lon, lat)."""
    lat0 = math.radians(p[1])
    kx, ky = 111_320 * math.cos(lat0), 110_540
    px, py = p[0] * kx, p[1] * ky
    ax, ay, bx, by = a[0] * kx, a[1] * ky, b[0] * kx, b[1] * ky
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist_linea_m(p, lineas: list[list]) -> float:
    return min((_dist_segmento_m(p, l[i], l[i + 1]) for l in lineas for i in range(len(l) - 1)), default=math.inf)


def _dentro(p, anillo) -> bool:
    d, j = False, len(anillo) - 1
    for i in range(len(anillo)):
        (xi, yi), (xj, yj) = anillo[i], anillo[j]
        if (yi > p[1]) != (yj > p[1]) and p[0] < (xj - xi) * (p[1] - yi) / ((yj - yi) or 1e-12) + xi:
            d = not d
        j = i
    return d


# ------------------------------------------------------------------------------------------------- censo
def _descargar() -> None:
    if ZIP.exists() and ZIP.stat().st_size > 1_000_000:
        return
    ZIP.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(URL_CENSO, headers={"User-Agent": "viqu/1.0"}), timeout=600) as r:
        ZIP.write_bytes(r.read())


def bloques_censales() -> list[dict]:
    """Manzanas (urbano) y entidades rurales con su población y centroide."""
    _descargar()
    z = zipfile.ZipFile(ZIP)
    out = []
    for capa, tipo in (("Manzanas", "manzana"), ("Entidades", "entidad")):
        nombre = next(n for n in z.namelist() if n.endswith(f"_{capa}.parquet"))
        t = pq.read_table(io.BytesIO(z.read(nombre)), columns=["COMUNA", "MANZENT", "n_per", "SHAPE"])
        for comuna, mz, n, w in zip(*(t.column(c).to_pylist() for c in ("COMUNA", "MANZENT", "n_per", "SHAPE"))):
            c = _wkb_centroide(w) if w else None
            if c and n:
                out.append({"comuna": str(comuna).title(), "id": mz, "n": int(n), "tipo": tipo, "lon": c[0], "lat": c[1]})
    return out


# ------------------------------------------------------------------------------------------------- activos OSM
def _cauce_con_km(lineas: list[list]) -> list[dict]:
    """Puntos {lat, lon, km} de la línea más larga (para reutilizar herramientas/impacto.proyectar)."""
    l = max(lineas, key=len)
    pts, km = [], 0.0
    for i, (lon, lat) in enumerate(l):
        if i:
            km += _dist_segmento_m((lon, lat), l[i - 1], l[i - 1]) / 1000
        pts.append({"lat": lat, "lon": lon, "km": round(km, 3)})
    return pts


def _clase(t: dict) -> str | None:
    if t.get("amenity") in ("school", "kindergarten", "college", "university"):
        return "educacion"
    if t.get("amenity") in ("hospital", "clinic", "doctors") or t.get("healthcare"):
        return "salud"
    if t.get("man_made") in ("water_works", "pumping_station", "water_tower") or t.get("waterway") == "dam":
        return "agua"
    if t.get("power") in ("substation", "plant"):
        return "energia"
    if t.get("landuse") == "industrial":
        return "industria"
    if t.get("highway") and t.get("bridge"):
        return "puente"
    if t.get("ford"):
        return "vado"
    if t.get("highway"):
        return "ruta"
    return None


def activos(qid: str, cauce: list[dict]) -> list[dict]:
    """Activos críticos de OSM a lo largo del cauce, con su clase y distancia al eje."""
    ruta = C.DATOS / "geo" / f"osm_activos_{qid}.json"
    if ruta.exists():
        osm = json.loads(ruta.read_text(encoding="utf-8"))
    else:
        linea = ",".join(f"{p['lat']:.5f},{p['lon']:.5f}" for p in cauce[::2] + [cauce[-1]])
        q = f"""[out:json][timeout:180];
(
  nwr(around:1000,{linea})[amenity~"^(school|kindergarten|college|university|hospital|clinic|doctors)$"];
  nwr(around:600,{linea})[landuse=industrial];
  nwr(around:400,{linea})[man_made~"^(water_works|pumping_station|water_tower)$"];
  nwr(around:400,{linea})[waterway=dam];
  nwr(around:600,{linea})[power~"^(substation|plant)$"];
  way(around:150,{linea})[highway][bridge];
  nwr(around:150,{linea})[ford];
  way(around:150,{linea})[highway~"^(trunk|primary|secondary|tertiary|motorway)$"];
);
out center tags;"""
        from herramientas.geografia import overpass
        osm = overpass(q)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(osm), encoding="utf-8")
    vistos = {}
    for el in osm.get("elements", []):
        t = el.get("tags", {})
        c = _clase(t)
        p = (el.get("lat"), el.get("lon")) if el["type"] == "node" else ((el.get("center") or {}).get("lat"),
                                                                         (el.get("center") or {}).get("lon"))
        if not c or p[0] is None:
            continue
        km, d = impacto.proyectar(p[0], p[1], cauce)
        nombre = t.get("name") or t.get("ref") or c
        clave = (c, nombre, round(km))
        if clave not in vistos or d < vistos[clave]["distancia_m"]:
            vistos[clave] = {"clase": c, "nombre": nombre, "lat": round(p[0], 6), "lon": round(p[1], 6),
                             "km": round(km, 2), "distancia_m": round(d), "fuente": f"OSM {el['type']}/{el['id']}"}
    return sorted(vistos.values(), key=lambda a: a["km"])


# ------------------------------------------------------------------------------------------------- cálculo
def construir() -> dict:
    s, h = geo.sitio(), geo.hidro()
    bloques = bloques_censales()
    cuencas = {c["nombre"]: c for c in h.get("cuencas", [])}
    salida = {"generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "franjas_m": list(FRANJAS_M),
              "pesos": CLASES, "poblacion_region_censo": sum(b["n"] for b in bloques),
              "fuentes": ["INE, Censo de Población y Vivienda 2024: cartografía censal (geoparquet R04), n_per por "
                          "manzana y entidad rural", "OpenStreetMap (ODbL) vía Overpass: activos críticos",
                          "geo/sitio.json y geo/hidro.json (cauces y cuencas)"],
              "metodo": "Franja = manzanas/entidades con centroide a ≤ D m del eje del cauce; cuenca = centroide dentro "
                        "del contorno. Estimación de escritorio: validar con el plan comunal y SENAPRED.",
              "quebradas": []}
    for qid, (nombre, fase) in QUEBRADAS.items():
        if nombre == s["quebrada"]["nombre"]:
            cauce = s["quebrada"]["cauce"]
            lineas = [[[p["lon"], p["lat"]] for p in cauce]]
        elif nombre in s.get("otras_quebradas", {}):
            lineas = s["otras_quebradas"][nombre]
            cauce = _cauce_con_km(lineas)
        else:
            continue
        lons = [x for l in lineas for x, _ in l]
        lats = [y for l in lineas for _, y in l]
        margen = 0.012                                             # ≈ 1,2 km: descarta lejos antes de medir
        cerca = [b for b in bloques if min(lons) - margen <= b["lon"] <= max(lons) + margen
                 and min(lats) - margen <= b["lat"] <= max(lats) + margen]
        dist = [(b, dist_linea_m((b["lon"], b["lat"]), lineas)) for b in cerca]
        franjas = {}
        for D in FRANJAS_M:
            sel = [b for b, d in dist if d <= D]
            comunas: dict[str, int] = {}
            for b in sel:
                comunas[b["comuna"]] = comunas.get(b["comuna"], 0) + b["n"]
            franjas[str(D)] = {"poblacion": sum(b["n"] for b in sel), "bloques": len(sel),
                               "urbana": sum(b["n"] for b in sel if b["tipo"] == "manzana"),
                               "rural": sum(b["n"] for b in sel if b["tipo"] == "entidad"), "por_comuna": comunas}
        cu = cuencas.get(nombre)
        pob_cuenca = sum(b["n"] for b in bloques if cu and _dentro((b["lon"], b["lat"]), cu["contorno"])) if cu else None
        acts = activos(qid, cauce)
        comuna = max(franjas["1000"]["por_comuna"], key=franjas["1000"]["por_comuna"].get, default="—")
        salida["quebradas"].append({
            "id": qid, "nombre": nombre, "fase": fase, "comuna": comuna, "largo_km": round(cauce[-1]["km"], 1),
            "franjas": franjas, "poblacion_cuenca": pob_cuenca,
            "activos": {c: sum(1 for a in acts if a["clase"] == c and a["distancia_m"] <= 1000) for c in CLASES},
            "activos_detalle": acts})
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    return salida


if __name__ == "__main__":
    r = construir()
    print("población de la región (censo):", r["poblacion_region_censo"])
    for q in r["quebradas"]:
        f = q["franjas"]
        print(f"{q['nombre']:<24} fase {q['fase']} · {q['comuna']:<12} · franja 300 m: {f['300']['poblacion']:>7} hab "
              f"· 1 km: {f['1000']['poblacion']:>7} · cuenca: {q['poblacion_cuenca']} · activos: {q['activos']}")
