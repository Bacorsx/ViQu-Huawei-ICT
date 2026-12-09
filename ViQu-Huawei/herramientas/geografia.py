"""Geografía real del piloto para el mapa de la app y el modelo de enlace (reemplaza las posiciones ilustrativas).

  python -m herramientas.geografia          # descarga lo necesario y escribe geo/sitio.json

Fuentes (todas abiertas, con atribución):
  * OpenStreetMap (Nominatim y Overpass, © colaboradores de OSM, ODbL): ubicación de INACAP La Serena (Av. Francisco de
    Aguirre 0389), trazado de las quebradas de La Serena y cerros con su cota.
  * Open-Meteo Elevation (Copernicus DEM GLO-90): cota a lo largo del cauce y perfil de terreno de cada enlace.
  * CEAZA-Met (GetListaEstaciones): estaciones meteorológicas de la región, como en el mapa de www.ceazamet.cl.

Con el perfil de cada enlace se calcula el despeje de la primera zona de Fresnel a 915 MHz (curvatura k = 4/3) y la
pérdida por difracción del obstáculo dominante (filo de cuchillo, ITU-R P.526). Esa pérdida es la que usa
config.PERDIDA_TERRENO_DB. Es una estimación de escritorio con un modelo de 90 m: se confirma con la medición en terreno
(RSSI/SNR por SF, docs/HARDWARE.md «Puesta en marcha»).
"""
from __future__ import annotations

import json
import math
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

import config as C

SALIDA = C.GEO / "sitio.json"
CACHE = C.DATOS / "geo"
UA = {"User-Agent": "edgeiot-tesis-inacap/1.0 (investigacion academica)"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
CAJA = (-30.2, -71.4, -29.5, -70.6)                      # La Serena y valle del Elqui (sur, oeste, norte, este)
QUEBRADA_PILOTO = "Quebrada Santa Gracia"
OTRAS = ["Quebrada Marquesa", "Quebrada de Talca", "Quebrada El Arrayán"]
F_GHZ, K_TIERRA = 0.915, 4 / 3
# altura de antena sobre el suelo (m): sensores en poste en la orilla, repetidor en mástil, RNode en el techo de INACAP
ANTENA_M = {"sensor": 3.0, "relay": 6.0, "gateway": 15.0}


def _json(url: str, datos: bytes | None = None, intentos: int = 6):
    for k in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=datos, headers=UA), timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:                                  # noqa: BLE001 — servicios públicos: reintentar
            time.sleep(10 * (k + 1))
    raise RuntimeError(f"no responde: {url[:80]}")


def _cache(nombre: str, fn):
    ruta = CACHE / nombre
    if ruta.exists():
        return json.loads(ruta.read_text(encoding="utf-8"))
    d = fn()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(d), encoding="utf-8")
    return d


def overpass(q: str):
    for url in OVERPASS:
        try:
            return _json(url, urllib.parse.urlencode({"data": q}).encode(), intentos=3)
        except RuntimeError:
            continue
    raise RuntimeError("Overpass no responde")


def km(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


_ELEV: dict = {}


def elevaciones(pts: list[tuple]) -> list[float]:
    ruta = CACHE / "elevaciones.json"
    if not _ELEV and ruta.exists():
        _ELEV.update({tuple(map(float, k.split(","))): v for k, v in json.loads(ruta.read_text()).items()})
    pts = [(round(p[0], 5), round(p[1], 5)) for p in pts]
    falta = [p for p in dict.fromkeys(pts) if p not in _ELEV]
    for i in range(0, len(falta), 100):
        lote = falta[i:i + 100]
        u = ("https://api.open-meteo.com/v1/elevation?latitude=" + ",".join(f"{p[0]:.5f}" for p in lote)
             + "&longitude=" + ",".join(f"{p[1]:.5f}" for p in lote))
        for p, e in zip(lote, _json(u)["elevation"]):
            _ELEV[p] = e
        time.sleep(2)
    if falta:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps({f"{k[0]},{k[1]}": v for k, v in _ELEV.items()}))
    return [_ELEV[p] for p in pts]


def cauce_principal(ways: list[dict]) -> list[tuple]:
    """Camino más largo del árbol de ways (cauce principal), de la desembocadura a la cabecera."""
    adj = defaultdict(set)
    for w in ways:
        g = [(round(p["lat"], 6), round(p["lon"], 6)) for p in w["geometry"]]
        for a, b in zip(g, g[1:]):
            adj[a].add(b)
            adj[b].add(a)

    def lejano(s):
        dist, prev, pila = {s: 0.0}, {s: None}, [s]
        while pila:
            u = pila.pop()
            for v in adj[u]:
                if v not in dist:
                    dist[v], prev[v] = dist[u] + km(u, v), u
                    pila.append(v)
        f = max(dist, key=dist.get)
        cam = [f]
        while prev[cam[-1]] is not None:
            cam.append(prev[cam[-1]])
        return f, cam

    a, _ = lejano(next(iter(adj)))
    _, cam = lejano(a)
    z = elevaciones([cam[0], cam[-1]])
    return cam if z[0] <= z[1] else cam[::-1]


def con_km(cam: list[tuple], cada_km: float = 0.25) -> list[dict]:
    out, acum, total, ult = [cam[0]], 0.0, [0.0], cam[0]
    for p in cam[1:]:
        acum += km(ult, p)
        ult = p
        if acum >= cada_km:
            out.append(p)
            total.append(total[-1] + acum)
            acum = 0.0
    z = elevaciones(out)
    return [{"lat": p[0], "lon": p[1], "elev_m": e, "km": round(k, 2)} for p, e, k in zip(out, z, total)]


def perfil(a: tuple, ha: float, b: tuple, hb: float, n: int = 80) -> dict:
    D = km(a, b)
    pts = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
    z = elevaciones(pts)
    za, zb, lam = z[0] + ha, z[-1] + hb, 0.3 / F_GHZ
    peor, v_max, puntos = 9.0, -9.0, []
    for i in range(n + 1):
        d1, d2 = D * i / n, D * (n - i) / n
        curv = d1 * d2 / (2 * K_TIERRA * 6371) * 1000
        linea = za + (zb - za) * i / n
        r1 = 17.32 * math.sqrt(d1 * d2 / (F_GHZ * D)) if 0 < i < n else 0.0
        puntos.append({"km": round(d1, 3), "terreno_m": round(z[i] + curv, 1), "linea_m": round(linea, 1),
                       "fresnel_inf_m": round(linea - 0.6 * r1, 1)})
        if 0 < i < n:
            h = z[i] + curv - linea
            peor = min(peor, -h / r1)
            v_max = max(v_max, h * math.sqrt(2 * D * 1000 / (lam * d1 * 1000 * d2 * 1000)))
    perdida = 0.0 if v_max <= -0.78 else 6.9 + 20 * math.log10(math.sqrt((v_max - 0.1) ** 2 + 1) + v_max - 0.1)
    return {"d_km": round(D, 2), "despeje_fresnel": round(peor, 2), "perdida_db": round(perdida, 1),
            "linea_de_vista": peor >= 0.6, "perfil": puntos}


def generar() -> dict:
    inacap = _cache("inacap.json", lambda: _json(
        "https://nominatim.openstreetmap.org/search?q=INACAP+La+Serena&format=json&limit=1")[0])
    s, w, n, e = CAJA
    nombres = "|".join(x.split(" ", 1)[1] for x in [QUEBRADA_PILOTO, *OTRAS])
    q = (f'[out:json][timeout:90];(way["waterway"]["name"~"{nombres}"]({s},{w},{n},{e});'
         f'node["natural"="peak"]["name"]({s},{w},{n},{e}););out tags geom;')
    osm = _cache("osm.json", lambda: overpass(q))
    por_nombre = defaultdict(list)
    cerros = []
    for el in osm["elements"]:
        if el["type"] == "way":
            por_nombre[el["tags"].get("name")].append(el)
        else:
            cerros.append({"nombre": el["tags"]["name"], "cota_m": float(el["tags"].get("ele", 0) or 0),
                           "lat": el["lat"], "lon": el["lon"]})
    piloto = con_km(cauce_principal(por_nombre[QUEBRADA_PILOTO]))
    otras_vias = {nm: [[[p["lon"], p["lat"]] for p in wy["geometry"]] for wy in por_nombre[nm]] for nm in OTRAS}

    gw = (float(inacap["lat"]), float(inacap["lon"]))
    equipos = {0: {"nombre": C.GATEWAY["nombre"], "rol": "gateway", "lat": gw[0], "lon": gw[1]}}
    equipos |= {nid: {"nombre": v["nombre"], "rol": v["rol"], "lat": v["lat"], "lon": v["lon"]} for nid, v in C.NODOS_BASE.items()}
    cotas = elevaciones([(v["lat"], v["lon"]) for v in equipos.values()])
    for (nid, v), z in zip(equipos.items(), cotas):
        v["cota_m"] = z
    pares = sorted({tuple(sorted(p)) for p in C.PERDIDA_TERRENO_DB} | {(0, 2), (2, 3), (1, 2)})
    enlaces = []
    for a, b in pares:
        ea, eb = equipos[a], equipos[b]
        r = perfil((ea["lat"], ea["lon"]), ANTENA_M[ea["rol"]], (eb["lat"], eb["lon"]), ANTENA_M[eb["rol"]])
        enlaces.append({"a": a, "b": b, **r})

    est_ceaza = []
    from herramientas import descarga_ceaza
    for x in descarga_ceaza.estaciones(red=True):
        x["d_piloto_km"] = round(min(km((x["lat"], x["lon"]), (C.NODOS_BASE[i]["lat"], C.NODOS_BASE[i]["lon"])) for i in (1, 3)), 1)
        est_ceaza.append(x)
    sitio = {"generado": time.strftime("%Y-%m-%d"), "inacap": {"lat": gw[0], "lon": gw[1], "direccion": inacap["display_name"]},
             "quebrada": {"nombre": QUEBRADA_PILOTO, "largo_km": piloto[-1]["km"], "cauce": piloto},
             "otras_quebradas": otras_vias, "cerros": cerros, "equipos": {str(k): v for k, v in equipos.items()},
             "enlaces": enlaces, "estaciones_ceaza": est_ceaza,
             "fuentes": ["© colaboradores de OpenStreetMap (ODbL): INACAP, quebradas y cerros",
                         "Open-Meteo Elevation API (Copernicus DEM GLO-90): cotas y perfiles",
                         "CEAZA-Met (www.ceazamet.cl): estaciones meteorológicas"]}
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(sitio, ensure_ascii=False), encoding="utf-8")
    return sitio


def main():
    s = generar()
    print(f"{s['quebrada']['nombre']}: {s['quebrada']['largo_km']} km de cauce; INACAP en {s['inacap']['lat']:.5f}, "
          f"{s['inacap']['lon']:.5f}; {len(s['estaciones_ceaza'])} estaciones CEAZA-Met")
    for e in s["enlaces"]:
        print(f"  {e['a']}–{e['b']}: {e['d_km']} km, despeje Fresnel {e['despeje_fresnel']}, pérdida por terreno "
              f"{e['perdida_db']} dB{' (línea de vista)' if e['linea_de_vista'] else ''}")
    print(f"→ {SALIDA}")


if __name__ == "__main__":
    main()
