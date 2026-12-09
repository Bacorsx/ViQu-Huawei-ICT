"""Red hidrográfica de la zona calculada con el relieve real, para el mapa hidrológico de la app.

  python -m herramientas.hidrografia        # escribe geo/hidro.json y geo/sombra.png

Qué hace (todo fuera de línea, con el Copernicus DEM GLO-30 que ya usa herramientas/relieve.py):
  1. Remuestrea el relieve a 3" (≈ 90 m) en la caja de La Serena y el valle bajo del Elqui.
  2. Rellena las depresiones (priority-flood con ε, Barnes et al. 2014) para que toda celda drene al mar o al borde.
  3. Dirección de flujo D8 (la vecina de mayor pendiente) y área aportante acumulada.
  4. Cauces = celdas con área aportante ≥ UMBRAL_KM2; orden de Strahler (1 = afluente de ladera de cerros y
     montañas, el orden sube en cada unión de dos cauces del mismo orden).
  5. Cuenca de cada quebrada (Santa Gracia, Marquesa, Talca y El Arrayán) aguas arriba de su junta con el río, con
     el cauce de OpenStreetMap para ubicar la junta; subcuenca aguas arriba de cada sensor.
  6. Parámetros morfométricos por cuenca: área, desnivel, largo del cauce principal, razón de Melton e índice de
     tipo de evento (Wilford et al. 2004) y tiempo de concentración por la fórmula de California
     (Tc = 0,95·(L³/H)^0,385 h, L en km, H en m), la misma que usa el Manual de Carreteras del MOP. Las fórmulas
     empíricas difieren mucho entre sí (pieza H4 de la lectura completa: Kirpich es poco fiable fuera de su cuenca de
     origen), así que además se informa el RANGO de tres: California/Kirpich, Giandotti y Témez (tiempos_concentracion).
  7. Sombreado del relieve (azimut 315°, altura 45°) como imagen semitransparente para el mapa.

Es una estimación de escritorio: el DEM de 30 m remuestreado a 90 m no ve canales de riego, alcantarillas ni obras
urbanas, y en el llano del Elqui los cauces calculados pueden apartarse del real. Los nombres y el trazado de
referencia son de OpenStreetMap; la red oficial de cuencas es la de la DGA (Banco Nacional de Aguas), que se debe
contrastar antes de usar estas cifras fuera de la tesis.

Dependencias solo de la herramienta: tifffile + imagecodecs (relieve) y Pillow (imagen, ya viene con Streamlit).
"""
from __future__ import annotations

import base64
import heapq
import io
import json
import math
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

import config as C
from herramientas import relieve as R

SALIDA = C.GEO / "hidro.json"
SOMBRA = C.GEO / "sombra.png"
SITIO = C.GEO / "sitio.json"
CAJA = (-30.45, -71.36, -29.35, -70.30)          # sur, oeste, norte, este: las cuatro cuencas enteras y el Elqui bajo
PASO_S = 3                                        # segundos de arco (≈ 90 m)
UMBRAL_KM2 = 1.0                                  # área aportante mínima para dibujar un cauce
RIO_KM2 = 400.0                                   # sin trazado OSM del Elqui: sobre esto el cauce es el río
QUEBRADAS = ["Quebrada Santa Gracia", "Quebrada Marquesa", "Quebrada de Talca", "Quebrada El Arrayán"]
JUNTA_KM = 1.5                                    # se toma la cuenca este tramo aguas arriba de la junta con el río
ATRIBUCION_OSM = "© colaboradores de OpenStreetMap (ODbL): nombre y trazado de referencia de las quebradas y del Río Elqui"
VECINOS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


# ------------------------------------------------------------------------------------------------ relieve
def grilla() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cota (m) en una grilla regular de PASO_S segundos; fila 0 = norte. Devuelve (z, lats, lons)."""
    sur, oeste, norte, este = CAJA
    paso = PASO_S / 3600
    lats = np.arange(norte - paso / 2, sur, -paso)
    lons = np.arange(oeste + paso / 2, este, paso)
    LA, LO = np.meshgrid(lats, lons, indexing="ij")
    z = R.Relieve().cota(LA.ravel(), LO.ravel()).reshape(LA.shape)
    return z.astype(np.float64), lats, lons


def tam_celda_m(lat: float) -> tuple[float, float]:
    """(alto, ancho) de una celda en metros a esa latitud."""
    a = PASO_S / 3600 * 111_320
    return a, a * math.cos(math.radians(lat))


# ------------------------------------------------------------------------------- hidrología sobre la grilla
def rellenar(z: np.ndarray, mar: np.ndarray, eps: float = 1e-3) -> np.ndarray:
    """Priority-flood con ε (Barnes, Lehman y Mulla 2014): sube cada depresión hasta su desborde más un ε por celda,
    de modo que toda celda tenga una vecina más baja. Semillas: el borde de la caja y el mar."""
    nf, nc = z.shape
    zf = z.ravel().tolist()
    cerrado = bytearray(nf * nc)
    heap = []
    sem = np.zeros_like(mar)
    sem[0, :] = sem[-1, :] = sem[:, 0] = sem[:, -1] = True
    sem |= mar
    for i in np.flatnonzero(sem):
        cerrado[i] = 1
        heap.append((zf[i], int(i)))
    heapq.heapify(heap)
    off = [df * nc + dc for df, dc in VECINOS]
    while heap:
        e, i = heapq.heappop(heap)
        f, c = divmod(i, nc)
        for (df, dc), o in zip(VECINOS, off):
            ff, cc = f + df, c + dc
            if ff < 0 or ff >= nf or cc < 0 or cc >= nc:
                continue
            j = i + o
            if cerrado[j]:
                continue
            cerrado[j] = 1
            if zf[j] <= e:
                zf[j] = e + eps
            heapq.heappush(heap, (zf[j], j))
    return np.asarray(zf).reshape(nf, nc)


def direcciones(zf: np.ndarray, mar: np.ndarray, lat_media: float) -> np.ndarray:
    """D8: índice lineal de la celda a la que drena cada celda (−1 en el mar y en las salidas del borde)."""
    nf, nc = zf.shape
    alto, ancho = tam_celda_m(lat_media)
    mejor = np.zeros((nf, nc))
    destino = np.full((nf, nc), -1, dtype=np.int64)
    pad = np.pad(zf, 1, constant_values=np.inf)
    idx = np.arange(nf * nc).reshape(nf, nc)
    pidx = np.pad(idx, 1, constant_values=-1)
    for df, dc in VECINOS:
        d = math.hypot(df * alto, dc * ancho)
        vec = pad[1 + df:1 + df + nf, 1 + dc:1 + dc + nc]
        pend = (zf - vec) / d
        m = pend > mejor
        mejor[m] = pend[m]
        destino[m] = pidx[1 + df:1 + df + nf, 1 + dc:1 + dc + nc][m]
    destino[mar] = -1
    return destino.ravel()


def acumular(zf: np.ndarray, destino: np.ndarray, area_celda_km2: float) -> tuple[np.ndarray, list[int]]:
    """Área aportante (km², incluye la propia celda) y el orden de cálculo (de la más alta a la más baja)."""
    orden = np.argsort(-zf.ravel(), kind="stable").tolist()
    acc = [area_celda_km2] * len(orden)
    dst = destino.tolist()
    for i in orden:
        j = dst[i]
        if j >= 0:
            acc[j] += acc[i]
    return np.asarray(acc), orden


def strahler(canal: np.ndarray, destino: np.ndarray, orden: list[int]) -> np.ndarray:
    n = len(canal)
    so = [0] * n
    maxi, cuenta = [0] * n, [0] * n
    can, dst = canal.tolist(), destino.tolist()
    for i in orden:
        if not can[i]:
            continue
        s = 1 if maxi[i] == 0 else (maxi[i] + 1 if cuenta[i] >= 2 else maxi[i])
        so[i] = s
        j = dst[i]
        if j >= 0 and can[j]:
            if s > maxi[j]:
                maxi[j], cuenta[j] = s, 1
            elif s == maxi[j]:
                cuenta[j] += 1
    return np.asarray(so)


def aguas_arriba(salida: int, destino: np.ndarray) -> np.ndarray:
    """Máscara (lineal) de las celdas que drenan a `salida`, incluida ella."""
    hijos = defaultdict(list)
    for i, j in enumerate(destino.tolist()):
        if j >= 0:
            hijos[j].append(i)
    m = np.zeros(len(destino), dtype=bool)
    pila = [salida]
    while pila:
        u = pila.pop()
        m[u] = True
        pila.extend(hijos.get(u, ()))
    return m


def _aguas_arriba_rapido(hijos: dict, salida: int, n: int) -> np.ndarray:
    m = np.zeros(n, dtype=bool)
    pila = [salida]
    while pila:
        u = pila.pop()
        m[u] = True
        pila.extend(hijos.get(u, ()))
    return m


def distancia_a_salida(zf: np.ndarray, destino: np.ndarray, lat_media: float) -> np.ndarray:
    """Largo del camino de flujo (km) desde cada celda hasta su salida, siguiendo la D8."""
    nf, nc = zf.shape
    alto, ancho = tam_celda_m(lat_media)
    orden = np.argsort(zf.ravel(), kind="stable").tolist()       # de la más baja a la más alta
    dst = destino.tolist()
    dist = [0.0] * len(dst)
    for i in orden:
        j = dst[i]
        if j >= 0:
            df, dc = j // nc - i // nc, j % nc - i % nc
            dist[i] = dist[j] + math.hypot(df * alto, dc * ancho) / 1000
    return np.asarray(dist)


# ------------------------------------------------------------------------------------------------ geometría
def _dp(pts: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    """Douglas-Peucker (tolerancia en grados)."""
    if len(pts) < 3:
        return pts
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy) or 1e-12
    dmax, k = 0.0, 0
    for i in range(1, len(pts) - 1):
        d = abs(dy * (pts[i][0] - x0) - dx * (pts[i][1] - y0)) / n
        if d > dmax:
            dmax, k = d, i
    if dmax <= tol:
        return [pts[0], pts[-1]]
    return _dp(pts[:k + 1], tol)[:-1] + _dp(pts[k:], tol)


def contorno(mascara: np.ndarray, lats: np.ndarray, lons: np.ndarray, tol: float) -> list[list[float]]:
    """Anillo exterior de una máscara 2D (bordes de celda encadenados), como [[lon, lat], ...] simplificado."""
    nf, nc = mascara.shape
    paso = PASO_S / 3600
    m = np.pad(mascara, 1)
    sig = {}
    # aristas orientadas con el interior a la izquierda, en coordenadas de vértice (fila, columna)
    f, c = np.nonzero(m[1:-1, 1:-1])
    for ff, cc in zip(f.tolist(), c.tolist()):
        if not m[ff, cc + 1]:                  # vecino norte vacío: arista superior, de oeste a este... (fila crece al sur)
            sig[(ff, cc + 1)] = (ff, cc)
        if not m[ff + 2, cc + 1]:              # sur
            sig[(ff + 1, cc)] = (ff + 1, cc + 1)
        if not m[ff + 1, cc]:                  # oeste
            sig[(ff, cc)] = (ff + 1, cc)
        if not m[ff + 1, cc + 2]:              # este
            sig[(ff + 1, cc + 1)] = (ff, cc + 1)
    anillos, vistos = [], set()
    for ini in list(sig):
        if ini in vistos:
            continue
        anillo, v = [], ini
        while v not in vistos and v in sig:
            vistos.add(v)
            anillo.append(v)
            v = sig[v]
        anillos.append(anillo)
    mayor = max(anillos, key=len)
    norte, oeste = lats[0] + paso / 2, lons[0] - paso / 2
    pts = [(oeste + cc * paso, norte - ff * paso) for ff, cc in mayor]
    lejos = max(range(len(pts)), key=lambda i: (pts[i][0] - pts[0][0]) ** 2 + (pts[i][1] - pts[0][1]) ** 2)
    pts = _dp(pts[:lejos + 1], tol)[:-1] + _dp(pts[lejos:] + [pts[0]], tol)   # un anillo se simplifica en dos mitades
    return [[round(x, 5), round(y, 5)] for x, y in pts]


def _km(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


# ------------------------------------------------------------------------------------------- morfometría
def tipo_evento(melton: float, largo_km: float) -> str:
    """Clasificación indicativa de Wilford et al. (2004, Landslides 1:61-66) para cuencas de montaña."""
    if melton > 0.53 and largo_km < 2.7:
        return "flujo de detritos"
    if melton >= 0.30:
        return "crecida con detritos"
    return "crecida"


def tiempos_concentracion(area_km2: float, largo_km: float, desnivel_cauce_m: float, h_media_m: float) -> dict:
    """Tc [h] por tres fórmulas empíricas de uso en Chile (Manual de Carreteras del MOP, vol. 3):
      California (Kirpich en unidades métricas): 0,95·(L³/H)^0,385
      Giandotti: (4·√A + 1,5·L) / (0,8·√Hm), Hm = altura media de la cuenca sobre la salida [m]
      Témez: 0,3·(L / J^0,25)^0,76, J = pendiente media del cauce [m/m]
    Ninguna se calibró en quebradas semiáridas de Coquimbo: se usan como rango, no como valor."""
    if largo_km <= 0 or area_km2 <= 0:
        return {}
    j = max(desnivel_cauce_m, 1.0) / (largo_km * 1000)
    return {"california_kirpich": 0.95 * (largo_km ** 3 / max(desnivel_cauce_m, 1.0)) ** 0.385,
            "giandotti": (4 * math.sqrt(area_km2) + 1.5 * largo_km) / (0.8 * math.sqrt(max(h_media_m, 1.0))),
            "temez": 0.3 * (largo_km / j ** 0.25) ** 0.76}


def morfometria(m: np.ndarray, salida: int, z: np.ndarray, dist: np.ndarray, area_celda_km2: float) -> dict:
    zr = z.ravel()
    area = float(m.sum() * area_celda_km2)
    h_max, h_sal = float(zr[m].max()), float(zr[salida])
    lejana = int(np.flatnonzero(m)[np.argmax(dist[m])])
    largo = float(dist[lejana] - dist[salida])
    desnivel_cauce = max(float(zr[lejana] - h_sal), 1.0)
    melton = (h_max - h_sal) / 1000 / math.sqrt(area) if area > 0 else 0.0
    tcs = tiempos_concentracion(area, largo, desnivel_cauce, float(zr[m].mean()) - h_sal)
    tc_h = tcs.get("california_kirpich", 0.0)
    return {"area_km2": round(area, 1), "cota_max_m": round(h_max), "cota_salida_m": round(h_sal),
            "largo_cauce_km": round(largo, 1), "pendiente_media_cauce": round(desnivel_cauce / (largo * 1000), 3)
            if largo else None, "melton": round(melton, 2), "tipo_evento": tipo_evento(melton, largo),
            "tc_h": round(tc_h, 1), "tc_min": round(tc_h * 60),
            "tc_rango_min": [round(min(tcs.values()) * 60), round(max(tcs.values()) * 60)] if tcs else None,
            "tc_formulas_min": {k: round(v * 60) for k, v in tcs.items()}}


# ------------------------------------------------------------------------------------------------- imagen
def sombreado(z: np.ndarray, lat_media: float, reduccion: int = 3) -> bytes:
    """PNG RGBA: sombras oscuras y luces claras semitransparentes, para que se lea en el tema claro y el oscuro."""
    from PIL import Image
    zz = z[: z.shape[0] // reduccion * reduccion, : z.shape[1] // reduccion * reduccion]
    zz = zz.reshape(zz.shape[0] // reduccion, reduccion, zz.shape[1] // reduccion, reduccion).mean(axis=(1, 3))
    alto, ancho = tam_celda_m(lat_media)
    gy, gx = np.gradient(zz, alto * reduccion, ancho * reduccion)
    pend = np.arctan(np.hypot(gx, gy))
    aspecto = np.arctan2(-gx, gy)
    az, alt = math.radians(315), math.radians(45)
    hs = np.sin(alt) * np.cos(pend) + np.cos(alt) * np.sin(pend) * np.cos(az - aspecto)
    hs = np.clip(hs, 0, 1)
    rgba = np.zeros((*hs.shape, 4), dtype=np.uint8)
    luz = hs > 0.72
    rgba[luz, :3] = 255
    rgba[..., 3] = np.clip(np.where(luz, (hs - 0.72) * 260, (0.72 - hs) * 230), 0, 140).astype(np.uint8)
    rgba[zz <= 0.5, 3] = 0
    buf = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buf, "PNG", optimize=True)
    return buf.getvalue()


# ------------------------------------------------------------------------------------------- generación
def _cauces_osm() -> dict[str, list[tuple[float, float]]]:
    """Puntos (lat, lon) de los cauces de referencia de OSM (datos/geo/osm.json de herramientas/geografia.py)."""
    try:
        osm = json.loads((C.DATOS / "geo" / "osm.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = defaultdict(list)
    for e in osm.get("elements", []):
        if e["type"] == "way" and e.get("tags", {}).get("name") in QUEBRADAS:
            out[e["tags"]["name"]].append([(p["lat"], p["lon"]) for p in e.get("geometry", [])])
    return out


def _rio_osm() -> list[list[tuple[float, float]]]:
    """Trazado del Río Elqui en OSM (Overpass, guardado en datos/geo/osm_rios.json). Vacío si no hay red."""
    from herramientas import geografia as G
    s, w, n, e = CAJA
    q = f'[out:json][timeout:90];way["waterway"="river"]({s},{w},{n},{e});out tags geom;'
    try:
        d = G._cache("osm_rios.json", lambda: G.overpass(q))
    except RuntimeError:
        return []
    return [[(p["lat"], p["lon"]) for p in x.get("geometry", [])] for x in d.get("elements", [])
            if "Elqui" in (x.get("tags", {}).get("name") or "")]


def mascara_rio(vias, lats, lons, radio: int = 3) -> np.ndarray:
    """Celdas a ≤ `radio` celdas del trazado OSM del río (densificado cada ~30 m)."""
    m = np.zeros((len(lats), len(lons)), dtype=bool)
    for v in vias:
        for a, b in zip(v, v[1:]):
            n = max(int(_km(a, b) * 1000 / 30), 1)
            for t in np.linspace(0, 1, n + 1):
                f, c = _celda(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, lats, lons)
                m[f, c] = True
    out = m.copy()
    for df in range(-radio, radio + 1):
        for dc in range(-radio, radio + 1):
            if df * df + dc * dc <= radio * radio:
                out |= np.roll(np.roll(m, df, 0), dc, 1)
    return out


def _celda(lat: float, lon: float, lats: np.ndarray, lons: np.ndarray) -> tuple[int, int]:
    paso = PASO_S / 3600
    return (int(np.clip(round((lats[0] - lat) / paso), 0, len(lats) - 1)),
            int(np.clip(round((lon - lons[0]) / paso), 0, len(lons) - 1)))


def _ajustar(lat, lon, acc2d, lats, lons, radio: int = 2, excluir: np.ndarray | None = None) -> tuple[int, int]:
    """La celda de mayor área aportante a ≤ `radio` celdas (el punto cae en el cauce calculado), sin saltar al río."""
    f, c = _celda(lat, lon, lats, lons)
    v = acc2d[max(f - radio, 0):f + radio + 1, max(c - radio, 0):c + radio + 1].copy()
    if excluir is not None:
        v[excluir[max(f - radio, 0):f + radio + 1, max(c - radio, 0):c + radio + 1]] = -1
    k = np.unravel_index(int(np.argmax(v)), v.shape)
    return max(f - radio, 0) + k[0], max(c - radio, 0) + k[1]


def _junta(vias: list[list[tuple]], z_de) -> list[tuple[float, float]]:
    """Cauce OSM ordenado desde la junta (punto más bajo) hacia arriba, recorriendo la vía que la contiene."""
    pts = [p for v in vias for p in v]
    cotas = z_de(pts)
    bajo = pts[int(np.argmin(cotas))]
    via = next(v for v in vias if bajo in v)
    return via if via[0] == bajo else via[::-1] if via[-1] == bajo else via


def generar() -> dict:
    t0 = datetime.now(timezone.utc)
    z, lats, lons = grilla()
    nf, nc = z.shape
    lat_media = float(lats.mean())
    alto, ancho = tam_celda_m(lat_media)
    area_celda = alto * ancho / 1e6
    mar = z <= 0.5
    zf = rellenar(z, mar)
    destino = direcciones(zf, mar, lat_media)
    acc, orden = acumular(zf, destino, area_celda)
    acc2d = acc.reshape(nf, nc)
    canal = (acc >= UMBRAL_KM2) & ~mar.ravel()
    so = strahler(canal, destino, orden)
    dist = distancia_a_salida(zf, destino, lat_media)
    hijos = defaultdict(list)
    for i, j in enumerate(destino.tolist()):
        if j >= 0:
            hijos[j].append(i)
    rel = R.Relieve()
    rio_osm = _rio_osm()
    cerca_rio = mascara_rio(rio_osm, lats, lons) if rio_osm else acc2d >= RIO_KM2
    rio = canal & cerca_rio.ravel() & (acc >= 50)              # el cauce calculado que sigue al Elqui de OSM

    # --- cuencas de las quebradas: aguas arriba de un punto del cauce OSM a JUNTA_KM de la junta con el río
    cuencas, etiqueta = [], np.full(nf * nc, -1, dtype=np.int32)
    osm = _cauces_osm()
    for k, nombre in enumerate(QUEBRADAS):
        if nombre not in osm:
            continue
        via = _junta(osm[nombre], lambda pts: rel.cota([p[0] for p in pts], [p[1] for p in pts]))
        recorrido, punto = 0.0, via[-1]
        for a, b in zip(via, via[1:]):
            recorrido += _km(a, b)
            if recorrido >= JUNTA_KM:
                punto = b
                break
        f, c = _ajustar(*punto, acc2d, lats, lons, radio=4, excluir=cerca_rio)
        sal = f * nc + c
        m = _aguas_arriba_rapido(hijos, sal, nf * nc)
        etiqueta[m & (etiqueta < 0)] = k
        dentro = sum(m[_celda(p[0], p[1], lats, lons)[0] * nc + _celda(p[0], p[1], lats, lons)[1]]
                     for v in osm[nombre] for p in v[::5]) / max(sum(len(v[::5]) for v in osm[nombre]), 1)
        cuencas.append({"id": k, "nombre": nombre, "salida": [round(float(lats[f]), 5), round(float(lons[c]), 5)],
                        **morfometria(m, sal, z, dist, area_celda),
                        "coincidencia_osm": round(float(dentro), 2),
                        "recortada": bool(m.reshape(nf, nc)[[0, -1], :].any() or m.reshape(nf, nc)[:, [0, -1]].any()),
                        "contorno": contorno(m.reshape(nf, nc), lats, lons, tol=PASO_S / 3600 * 0.8)})

    # --- subcuenca aguas arriba de cada sensor de todas las fases
    sensores = {}
    for fase in ("piloto", "zona", "compartida"):
        try:
            plan = json.loads((C.GEO / f"red_{fase}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for s in plan["sensores"]:
            sensores[s["id"]] = s
    subcuencas = []
    for nid, s in sorted(sensores.items()):
        for radio in (3, 6):                           # junto al río el cauce calculado puede quedar más lejos
            f, c = _ajustar(s["lat"], s["lon"], acc2d, lats, lons, radio=radio, excluir=cerca_rio)
            if acc2d[f, c] >= 5:
                break
        sal = f * nc + c
        m = _aguas_arriba_rapido(hijos, sal, nf * nc)
        subcuencas.append({"id": nid, "nombre": s["nombre"], "quebrada": s.get("quebrada"),
                           "punto_cauce": [round(float(lats[f]), 5), round(float(lons[c]), 5)],
                           "desplazamiento_m": round(_km((s["lat"], s["lon"]), (lats[f], lons[c])) * 1000),
                           **morfometria(m, sal, z, dist, area_celda),
                           "contorno": contorno(m.reshape(nf, nc), lats, lons, tol=PASO_S / 3600 * 1.0)})

    # --- cauces: tramos entre uniones, con orden, área aportante, cuenca y si es el río principal
    n_arriba = np.zeros(nf * nc, dtype=np.int32)
    dst = destino.tolist()
    for i in np.flatnonzero(canal).tolist():
        j = dst[i]
        if j >= 0 and canal[j]:
            n_arriba[j] += 1
    inicios = np.flatnonzero(canal & (n_arriba != 1)).tolist()
    tramos = []
    paso = PASO_S / 3600
    for ini in inicios:
        cam = [ini]
        u = dst[ini]
        while u >= 0 and canal[u]:
            cam.append(u)
            if n_arriba[u] != 1:
                break
            u = dst[u]
        if len(cam) < 2:
            continue
        pts = [(float(lons[i % nc]), float(lats[i // nc])) for i in cam]
        pts = _dp(pts, paso * 0.6)
        a_fin = float(acc[cam[-2]])
        if etiqueta[cam[0]] < 0 and not rio[cam[len(cam) // 2]] and so[cam[0]] < 4:
            continue                                   # fuera de las cuatro cuencas: solo los cauces mayores
        tramos.append({"p": [[round(x, 5), round(y, 5)] for x, y in pts], "o": int(so[cam[0]]),
                       "a": round(a_fin, 1), "c": int(etiqueta[cam[0]]), "rio": bool(rio[cam[len(cam) // 2]])})
    meta = {
        "generado": t0.isoformat(timespec="seconds"),
        "caja": CAJA, "paso_s": PASO_S, "celda_m": [round(alto), round(ancho)],
        "umbral_cauce_km2": UMBRAL_KM2, "umbral_rio_km2": RIO_KM2,
        "rio_principal": "Río Elqui",
        "cuencas": cuencas, "subcuencas": subcuencas, "cauces": tramos,
        "sombra": {"archivo": SOMBRA.name, "limites": [float(lons[0] - paso / 2), float(lats[-1] - paso / 2),
                                                        float(lons[-1] + paso / 2), float(lats[0] + paso / 2)]},
        "metodo": ("Copernicus DEM GLO-30 remuestreado a 3\" (≈ 90 m); relleno priority-flood con ε; dirección D8; "
                   f"cauces con área aportante ≥ {UMBRAL_KM2:g} km²; orden de Strahler; Tc por fórmula de California; "
                   "razón de Melton con la clasificación de Wilford et al. (2004)."),
        "advertencia": ("Estimación de escritorio con relieve de 90 m: no ve canales, obras ni el cauce urbano. "
                        "Contrastar con la red de cuencas de la DGA (BNA) y en terreno."),
        "fuentes": [R.ATRIBUCION, ATRIBUCION_OSM],
    }
    SOMBRA.write_bytes(sombreado(z, lat_media))
    SALIDA.write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return meta


def imagen_base64() -> str:
    return "data:image/png;base64," + base64.b64encode(SOMBRA.read_bytes()).decode()


if __name__ == "__main__":
    import time
    t = time.time()
    h = generar()
    print(f"✓ {SALIDA.name}: {len(h['cauces'])} tramos de cauce, {SALIDA.stat().st_size / 1e3:.0f} kB; "
          f"{SOMBRA.name}: {SOMBRA.stat().st_size / 1e3:.0f} kB · {time.time() - t:.0f} s")
    for c in h["cuencas"]:
        print(f"  {c['nombre']:<24} {c['area_km2']:>7} km² · cauce {c['largo_cauce_km']} km · cotas "
              f"{c['cota_salida_m']}–{c['cota_max_m']} m · Melton {c['melton']} ({c['tipo_evento']}) · "
              f"Tc ≈ {c['tc_h']} h · coincide con OSM {c['coincidencia_osm']:.0%}" + (" · RECORTADA" if c["recortada"] else ""))
    for s in h["subcuencas"]:
        print(f"  N{s['id']:02d} {s['area_km2']:>7} km² · Tc ≈ {s['tc_h']} h (rango {s['tc_rango_min']} min) · desplazado {s['desplazamiento_m']} m · "
              f"{s['tipo_evento']}")
