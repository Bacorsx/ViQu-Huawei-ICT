"""Planifica la red LoRa/Reticulum con el relieve real: gateway en Cerro Grande, repetidores mínimos para que cada
sensor llegue al gateway, y gateways adicionales (con enlace satelital) donde la red de Cerro Grande no alcanza.

  python -m herramientas.planificar_red --fase piloto     # Quebrada Santa Gracia (N01 cabecera, N03 salida)
  python -m herramientas.planificar_red --fase zona       # + Marquesa, de Talca y El Arrayán
  python -m herramientas.planificar_red --fase compartida # zona + sensores de clientes privados en quebradas cercanas

Escribe geo/red_<fase>.json, que leen la simulación (config.py) y la app (mapa y cobertura).

Supuestos (config.RED, config.LORA; todos a confirmar en terreno, TRL 5):
  * Presupuesto de enlace y pérdida por terreno de comun/enlace_lora.py (Deygout sobre Copernicus GLO-30).
  * Un salto sirve si su margen sobre el límite de demodulación del SF es ≥ RED["margen_min_db"].
  * Cada sensor llega al gateway en ≤ RED["saltos_max"] saltos; los sensores no retransmiten (solo los repetidores).
  * Candidatos a repetidor: cumbres del relieve (máximos locales cada 300 m) y cerros con nombre de OpenStreetMap, a
    ≤ RED["radio_candidatos_km"] de algún sensor.
  * Búsqueda voraz: se agrega el repetidor (o par de repetidores) que conecta más sensores nuevos; si ninguno sirve,
    se propone un gateway adicional en la cumbre que ve más sensores sin cobertura.
  * Fase «compartida»: la misma red (gateway y repetidores) da servicio a sensores de clientes privados que deben
    vigilar una quebrada cercana (config.CLIENTES). Cliente y ubicación son ILUSTRATIVOS: muestran el modelo de red
    compartida, no un acuerdo existente.
  * En las otras quebradas la ubicación de los sensores es ILUSTRATIVA (salida = punto más bajo del cauce de OSM;
    cabecera = punto del cauce a ~7 km de la salida), porque no hay reconocimiento en terreno.
"""
from __future__ import annotations

import argparse
import itertools
import json
from datetime import datetime, timezone

import numpy as np

import config as C
from comun import enlace_lora as EL
from herramientas.relieve import ATRIBUCION, Relieve

SALIDA = C.GEO
SITIO = SALIDA / "sitio.json"


def _sensores_piloto() -> list[dict]:
    return [{"id": nid, "nombre": v["nombre"], "lat": v["lat"], "lon": v["lon"], "quebrada": v["quebrada"],
             "posicion": v["posicion"], "ilustrativo": False}
            for nid, v in sorted(C.SENSORES_PILOTO.items())]


def _sensores_otras(relieve: Relieve, sitio: dict, primer_id: int) -> list[dict]:
    out, nid = [], primer_id
    for nombre, ways in sitio.get("otras_quebradas", {}).items():
        pts = np.array([p for w in ways for p in w])                    # [lon, lat]
        z = relieve.cota(pts[:, 1], pts[:, 0])
        i_sal = int(np.argmin(z))
        sal = (pts[i_sal, 1], pts[i_sal, 0])
        dist = np.array([EL.distancia_km(sal, (p[1], p[0])) for p in pts])
        mas_alto = z > z[i_sal] + 30
        i_cab = int(np.argmin(np.where(mas_alto, np.abs(dist - 7.0), np.inf)))
        for pos, i in (("cabecera", i_cab), ("salida", i_sal)):
            out.append({"id": nid, "nombre": f"N{nid:02d} Sensor {nombre} · {pos} (ubicación ilustrativa)",
                        "lat": round(float(pts[i, 1]), 6), "lon": round(float(pts[i, 0]), 6), "quebrada": nombre,
                        "posicion": pos, "ilustrativo": True})
            nid += 1
    return out


def _sensores_clientes(relieve: Relieve, primer_id: int) -> list[dict]:
    """Un sensor por cliente privado, sobre el cauce OSM de la quebrada que le interesa (config.CLIENTES)."""
    from herramientas import geografia as G
    nombres = "|".join(c["quebrada"] for k, c in C.CLIENTES.items() if k != "publico")
    sur, oeste, norte, este = (-30.45, -71.36, -29.35, -70.30)
    q = f'[out:json][timeout:90];way["waterway"]["name"~"^({nombres})$"]({sur},{oeste},{norte},{este});out tags geom;'
    try:
        osm = G._cache("osm_clientes.json", lambda: G.overpass(q))
    except RuntimeError:
        return []
    out, nid = [], primer_id
    for clave, cli in C.CLIENTES.items():
        if clave == "publico":
            continue
        pts = [(p["lat"], p["lon"]) for e in osm["elements"] if e.get("tags", {}).get("name") == cli["quebrada"]
               for p in e.get("geometry", [])]
        if not pts:
            continue
        z = relieve.cota([p[0] for p in pts], [p[1] for p in pts])
        sal = pts[int(np.argmin(z))]
        dist = np.array([EL.distancia_km(sal, p) for p in pts])
        i = int(np.argmin(np.abs(dist - cli["km_desde_salida"])))
        out.append({"id": nid, "nombre": f"N{nid:02d} Sensor {cli['quebrada']} · {cli['nombre']} (ubicación ilustrativa)",
                    "lat": round(pts[i][0], 6), "lon": round(pts[i][1], 6), "quebrada": cli["quebrada"],
                    "posicion": "salida", "ilustrativo": True, "cliente": clave})
        nid += 1
    return out


class Planificador:
    def __init__(self, relieve: Relieve):
        self.r = relieve
        self._cache: dict = {}

    def salto(self, a: dict, b: dict) -> dict:
        """Presupuesto de un salto entre dos equipos (simétrico)."""
        clave = tuple(sorted(((a["lat"], a["lon"], a["rol"]), (b["lat"], b["lon"], b["rol"]))))
        if clave not in self._cache:
            d = EL.distancia_km((a["lat"], a["lon"]), (b["lat"], b["lon"]))
            if d > C.RED["distancia_max_km"]:
                self._cache[clave] = {"d_km": round(d, 2), "perdida_db": None, "margen_db": -99.0}
            else:
                ant = C.RED["antena"]
                x, z = EL.perfil(self.r.cota, (a["lat"], a["lon"]), ant[a["rol"]]["altura_m"],
                                 (b["lat"], b["lon"]), ant[b["rol"]]["altura_m"])
                t = EL.perdida_terreno_db(x, z, C.LORA["frecuencia_mhz"])
                p = EL.presupuesto(d, t["perdida_db"], C.LORA["sf"], C.LORA["potencia_dbm"],
                                   ant[a["rol"]]["ganancia_dbi"], ant[b["rol"]]["ganancia_dbi"],
                                   2 * C.LORA["perdida_cable_db"], C.LORA["ancho_banda_khz"] * 1e3,
                                   C.LORA["frecuencia_mhz"])
                self._cache[clave] = {"d_km": round(d, 2), "perdida_db": t["perdida_db"],
                                      "linea_de_vista": t["linea_de_vista"], **p}
        return self._cache[clave]

    def perfil_resumido(self, a: dict, b: dict, n: int = 80) -> dict:
        """Perfil para dibujar en la app (n puntos): terreno con curvatura, línea entre antenas y 60 % de la 1.ª zona
        de Fresnel; y el despeje más desfavorable (≥ 0,6 = zona de Fresnel libre)."""
        ant = C.RED["antena"]
        x, z = EL.perfil(self.r.cota, (a["lat"], a["lon"]), ant[a["rol"]]["altura_m"],
                         (b["lat"], b["lon"]), ant[b["rol"]]["altura_m"])
        D = x[-1]
        f_ghz = C.LORA["frecuencia_mhz"] / 1000
        idx = np.linspace(0, len(x) - 1, n + 1).round().astype(int)
        puntos, peor = [], 9.0
        for i in idx:
            d1, d2 = x[i], D - x[i]
            linea = z[0] + (z[-1] - z[0]) * d1 / D
            r1 = 17.32 * np.sqrt(d1 / 1000 * d2 / 1000 / (f_ghz * D / 1000)) if 0 < i < len(x) - 1 else 0.0
            ter = z[i] - (ant[a["rol"]]["altura_m"] if i == 0 else ant[b["rol"]]["altura_m"] if i == len(x) - 1 else 0)
            puntos.append({"km": round(d1 / 1000, 3), "terreno_m": round(float(ter), 1), "linea_m": round(float(linea), 1),
                           "fresnel_inf_m": round(float(linea - 0.6 * r1), 1)})
            if r1 > 0:
                peor = min(peor, float((linea - z[i]) / r1))
        return {"perfil": puntos, "despeje_fresnel": round(peor, 2)}

    def ok(self, a, b) -> bool:
        return self.salto(a, b)["margen_db"] >= C.RED["margen_min_db"]

    def rutas(self, sensores: list[dict], reps: list[dict], gws: list[dict]) -> dict[int, list[dict]]:
        """Ruta más corta (en saltos, ≤ saltos_max) de cada sensor a algún gateway, pasando solo por repetidores."""
        # distancia en saltos desde los gateways hacia cada repetidor (BFS), y el siguiente salto hacia el gateway
        nivel, sig = {}, {}
        frontera = []
        for g in gws:
            nivel[id(g)] = 0
            frontera.append(g)
        while frontera:
            nueva = []
            for u in frontera:
                for r in reps:
                    if id(r) not in nivel and self.ok(u, r):
                        nivel[id(r)], sig[id(r)] = nivel[id(u)] + 1, u
                        nueva.append(r)
            frontera = nueva
        out = {}
        for s in sensores:
            mejor = None
            for u in gws + reps:
                if id(u) in nivel and nivel[id(u)] + 1 <= C.RED["saltos_max"] and self.ok(s, u):
                    if mejor is None or nivel[id(u)] < nivel[id(mejor)] or (
                            nivel[id(u)] == nivel[id(mejor)] and self.salto(s, u)["margen_db"] > self.salto(s, mejor)["margen_db"]):
                        mejor = u
            if mejor is not None:
                camino, u = [s], mejor
                while u is not None:
                    camino.append(u)
                    u = sig.get(id(u))
                out[s["id"]] = camino
        return out

    def planificar(self, sensores, candidatos, gws) -> tuple[list, list, dict]:
        reps: list[dict] = []
        while True:
            cubiertos = self.rutas(sensores, reps, gws)
            faltan = [s for s in sensores if s["id"] not in cubiertos]
            if not faltan:
                break
            libres = [c for c in candidatos if all(c is not r for r in reps) and all(c is not g for g in gws)]
            # 1) un repetidor; 2) un par (los 20 candidatos que ven más sensores sin cobertura); 3) gateway nuevo
            mejor, ganancia = None, 0
            for c in libres:
                g = len(self.rutas(faltan, reps + [c], gws))
                if g > ganancia:
                    mejor, ganancia = [c], g
            if not mejor:
                top = sorted(libres, key=lambda c: -sum(self.ok(s, c) for s in faltan))[:20]
                for a, b in itertools.combinations(top, 2):
                    g = len(self.rutas(faltan, reps + [a, b], gws))
                    if g > ganancia:
                        mejor, ganancia = [a, b], g
            if mejor:
                reps += mejor
                continue
            nuevo = max(libres, key=lambda c: sum(self.ok(s, c) for s in faltan), default=None)
            if nuevo is None or not any(self.ok(s, nuevo) for s in faltan):
                break                                       # quedan sensores sin cobertura posible
            gws.append({**nuevo, "rol": "gateway", "adicional": True})
            candidatos = [c for c in candidatos if c is not nuevo]
        return reps, gws, self.rutas(sensores, reps, gws)

    def respaldo(self, sensores, reps, gws, rutas, candidatos) -> dict[int, list[dict]]:
        """Segundo camino para cada sensor que no comparta el primer salto con el principal: una alerta temprana no
        puede depender de un solo enlace. Agrega a `reps` los repetidores que hagan falta (los que dan respaldo a más
        sensores) y devuelve {id sensor: camino de respaldo}."""
        out: dict[int, list[dict]] = {}
        for _ in range(len(sensores)):
            faltan = [s for s in sensores if s["id"] in rutas and s["id"] not in out]
            if not faltan:
                break
            mejor, cubre, nota = None, {}, (-1, False, -99.0)
            for c in [*reps, *[c for c in candidatos if all(c is not r for r in reps)]]:
                caminos = {}
                for s in faltan:
                    primero = rutas[s["id"]][1]
                    if c is primero or not self.ok(s, c):
                        continue
                    sub = self.rutas([{**c, "id": -1}], [r for r in reps if r is not c and r is not primero], gws)
                    cam = sub.get(-1)
                    if cam and len(cam) <= C.RED["saltos_max"]:
                        caminos[s["id"]] = [s, c, *cam[1:]]
                if not caminos:
                    continue
                # más sensores con respaldo; a igualdad, reusar un repetidor ya elegido; luego el de mayor margen
                margen = min(self.salto(a, b)["margen_db"] for cam in caminos.values() for a, b in zip(cam, cam[1:]))
                n = (len(caminos), any(c is r for r in reps), margen)
                if n > nota:
                    mejor, cubre, nota = c, caminos, n
            if not cubre:
                break
            if all(mejor is not r for r in reps):
                reps.append(mejor)
            out |= cubre
        return out


def _candidatos(relieve: Relieve, sitio: dict, sensores: list[dict]) -> list[dict]:
    radio = C.RED["radio_candidatos_km"]
    sur = min(s["lat"] for s in sensores) - radio / 111
    norte = max(s["lat"] for s in sensores) + radio / 111
    oeste = min(s["lon"] for s in sensores) - radio / 96
    este = max(s["lon"] for s in sensores) + radio / 96
    picos = relieve.maximos_locales((sur, oeste, norte, este), C.RED["celda_candidatos_m"])
    cerca = [p for p in picos if min(EL.distancia_km((p[0], p[1]), (s["lat"], s["lon"])) for s in sensores) <= radio]
    cands = [{"lat": round(p[0], 6), "lon": round(p[1], 6), "cota_m": round(p[2]), "nombre": f"Cumbre {round(p[2])} m",
              "rol": "relay"} for p in cerca[:C.RED["candidatos_max"]]]
    for c in sitio.get("cerros", []):
        if c.get("cota_m") and min(EL.distancia_km((c["lat"], c["lon"]), (s["lat"], s["lon"])) for s in sensores) <= radio:
            cands.append({"lat": c["lat"], "lon": c["lon"], "cota_m": c["cota_m"], "nombre": c["nombre"], "rol": "relay"})
    return cands


def generar(fase: str) -> dict:
    sitio = json.loads(SITIO.read_text(encoding="utf-8"))
    r = Relieve()
    sensores = _sensores_piloto()
    if fase in ("zona", "compartida"):
        sensores += _sensores_otras(r, sitio, primer_id=11)
    if fase == "compartida":
        sensores += _sensores_clientes(r, primer_id=21)
    for s in sensores:
        s["rol"] = "sensor"
        s["cota_m"] = round(float(r.cota([s["lat"]], [s["lon"]])[0]))
    gw = {"id": 0, "rol": "gateway", **C.GATEWAY_SITIO}
    pl = Planificador(r)
    cands = _candidatos(r, sitio, sensores)
    reps, gws, rutas = pl.planificar(sensores, cands, [gw])
    resp = pl.respaldo(sensores, reps, gws, rutas, cands) if C.RED.get("respaldo", True) else {}
    # ids: el primer repetidor conserva el 2 (N02 del piloto); luego 4, 5, … y desde 31 los de la zona
    libres = iter([2] + list(range(4, 11)) + list(range(31, 99)))
    for rep in reps:
        rep["id"] = next(libres)
        rep["nombre"] = f"N{rep['id']:02d} Repetidor ({rep['nombre']})"
    extra = iter(range(91, 99))
    for g in gws[1:]:
        g["id"] = next(extra)
        g["nombre"] = f"GW{g['id']} Gateway adicional ({g['nombre']}) con enlace satelital"
    for rep in reps:                                # ruta de cada repetidor al gateway (para sus tramas de estado)
        cam = pl.rutas([rep], [x for x in reps if x is not rep], gws).get(rep["id"])
        rep["via"] = [u["id"] for u in cam[1:-1]] if cam else None
        rep["gateway"] = cam[-1]["id"] if cam else None
    equipos = [gw, *gws[1:], *reps, *sensores]
    usados = {(min(a["id"], b["id"]), max(a["id"], b["id"]))
              for cam in [*rutas.values(), *resp.values()] for a, b in zip(cam, cam[1:])}
    enlaces = []
    for a, b in itertools.combinations(equipos, 2):
        s = pl.salto(a, b)
        if s["perdida_db"] is None:
            continue
        k = (min(a["id"], b["id"]), max(a["id"], b["id"]))
        e = {"a": k[0], "b": k[1], **s, "usado": k in usados, "cerrado": s["margen_db"] >= C.RED["margen_min_db"]}
        if k in usados or 0 in k:                  # perfil solo de los enlaces que se dibujan o eligen en la app
            e |= pl.perfil_resumido(a, b)
        enlaces.append(e)
    cobertura = {}
    for s in sensores:
        cam = rutas.get(s["id"])
        cobertura.setdefault(s["quebrada"], []).append({
            "id": s["id"], "posicion": s["posicion"], "cubierto": cam is not None,
            "via": [u["id"] for u in cam[1:-1]] if cam else None, "gateway": cam[-1]["id"] if cam else None,
            "saltos": len(cam) - 1 if cam else None,
            "margen_min_db": min(pl.salto(a, b)["margen_db"] for a, b in zip(cam, cam[1:])) if cam else None,
            "via_respaldo": [u["id"] for u in resp[s["id"]][1:-1]] if s["id"] in resp else None,
            "margen_respaldo_db": (min(pl.salto(a, b)["margen_db"] for a, b in zip(resp[s["id"]], resp[s["id"]][1:]))
                                   if s["id"] in resp else None)})
    limpiar = lambda e: {k: v for k, v in e.items() if k in ("id", "nombre", "rol", "lat", "lon", "cota_m", "quebrada",  # noqa: E731
                                                              "posicion", "ilustrativo", "adicional", "via", "gateway",
                                                              "cliente")}
    return {"fase": fase, "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "supuestos": {"lora": C.LORA, "red": C.RED, "metodo": "Deygout (ITU-R P.526) sobre Copernicus GLO-30"},
            "central": C.CENTRAL, "gateways": [limpiar(g) for g in gws], "repetidores": [limpiar(x) for x in reps],
            "sensores": [limpiar(s) for s in sensores], "enlaces": enlaces, "cobertura": cobertura,
            "fuentes": [ATRIBUCION, "© colaboradores de OpenStreetMap (ODbL): cauces y cerros",
                        "CEAZA-Met: ubicación de la estación Cerro Grande"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fase", choices=list(C.FASES), default="piloto")
    a = ap.parse_args()
    red = generar(a.fase)
    ruta = SALIDA / f"red_{a.fase}.json"
    ruta.write_text(json.dumps(red, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✓ {ruta}")
    print(f"  gateways: {len(red['gateways'])} · repetidores: {len(red['repetidores'])} · sensores: {len(red['sensores'])}")
    for g in red["gateways"]:
        print(f"  {g['nombre']} ({g['lat']:.5f}, {g['lon']:.5f})")
    for x in red["repetidores"]:
        print(f"  {x['nombre']} ({x['lat']:.5f}, {x['lon']:.5f}, {x.get('cota_m')} m)")
    for q, ss in red["cobertura"].items():
        for s in ss:
            print(f"  {q} · {s['posicion']}: " + (f"vía {s['via']} → GW{s['gateway']}, {s['saltos']} saltos, margen "
                                                  f"mín. {s['margen_min_db']} dB" if s["cubierto"] else "SIN COBERTURA")
                  + (f" · respaldo vía {s['via_respaldo']} ({s['margen_respaldo_db']} dB)" if s.get("via_respaldo") else ""))


if __name__ == "__main__":
    main()
