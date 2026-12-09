"""Descarga las fuentes que piden clave (hoy, la DMC) y las deja listas para la app.

  python -m herramientas.descargar_fuentes --crear     copia credenciales.ejemplo.json → credenciales.json (para pegar la clave)
  python -m herramientas.descargar_fuentes --probar    comprueba la clave con una consulta mínima
  python -m herramientas.descargar_fuentes             estaciones DMC de la Región de Coquimbo y sus datos en las fechas de
                                                       los eventos históricos (EVENTOS, abajo)

Las claves salen de comun/credenciales.py (variables de entorno o credenciales.json, que no se sube a git). Lo descargado
queda en datos/fuentes/dmc/ (caché; no se versiona) y un resumen en datos/fuentes/estado.json. Son las series históricas con
que se entrena y valida el modelo en la central (OE5). Sin clave o con la clave rechazada, el programa lo dice y termina
sin error.

Servicio DMC (documentación pública):
  getEstacionesRedEma                       estaciones automáticas: codigoNacional, latitud, longitud, altura, NombreRegion
  getDatosRecientesEma/{codigo}/{año}/{mes} datos cada 15 min del mes: momento (UTC), temperatura, aguaCaidaDelMinuto,
                                            aguaCaida6Horas, aguaCaida24Horas…
Con datos cada 15 min, la lluvia del minuto no alcanza para el total: la serie horaria se arma con aguaCaida6Horas (cada
6 h) repartida en partes iguales, y se marca su resolución; si el registro es minuto a minuto, se suma aguaCaidaDelMinuto.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

import config as C

# Eventos históricos de la Región de Coquimbo cuyos meses se descargan (validación del modelo con datos reales, OE5)
EVENTOS = [
    {"id": "2015-03", "nombre": "Núcleo frío de marzo de 2015", "desde": "2015-03-23", "hasta": "2015-03-27"},
    {"id": "2017-05", "nombre": "Sistema frontal de mayo de 2017", "desde": "2017-05-10", "hasta": "2017-05-14"},
    {"id": "2026-07", "nombre": "Temporal de julio de 2026", "desde": "2026-07-15", "hasta": "2026-07-21"},
]
from comun import credenciales as CR

DIR = C.DATOS / "fuentes"
DIR_DMC = DIR / "dmc"
ESTADO = DIR / "estado.json"


class SinClave(Exception):
    pass


class ClaveRechazada(Exception):
    pass


def _url(ruta: str, cred: dict) -> str:
    return f"{C.FUENTES['dmc']['base']}/{ruta}?" + urllib.parse.urlencode({"usuario": cred["usuario"], "token": cred["token"]})


def _pedir(ruta: str, cred: dict, cache: str | None = None, refrescar: bool = False) -> dict:
    archivo = DIR_DMC / cache if cache else None
    if archivo is not None and archivo.exists() and not refrescar:
        return json.loads(archivo.read_text(encoding="utf-8"))
    with urllib.request.urlopen(urllib.request.Request(_url(ruta, cred), headers={"User-Agent": "vigia-quebrada/1.0"}),
                                timeout=90) as r:
        txt = r.read().decode("utf-8", "replace")
    try:
        d = json.loads(txt)
    except ValueError:
        if "sin informaci" in txt.strip().lower():           # estación sin datos ese mes (p. ej. aún no instalada): no es error
            d = {}
        else:
            raise RuntimeError(f"respuesta no JSON: {txt[:120]!r}")
    msg = str(d.get("mensaje", "")) if isinstance(d, dict) else ""
    if msg and ("bloque" in msg.lower() or "token" in msg.lower() or "usuario" in msg.lower()):
        raise ClaveRechazada(msg)
    if archivo is not None:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d


def _cred() -> dict:
    c = CR.obtener("dmc")
    if c is None:
        raise SinClave("falta la clave de la DMC: copia credenciales.ejemplo.json como credenciales.json y pega usuario y token "
                       "(o define DMC_USUARIO y DMC_TOKEN)")
    return c


def _registros(d) -> list[dict]:
    """Lista de registros con 'momento' dentro de la respuesta, esté donde esté."""
    if isinstance(d, list):
        if d and isinstance(d[0], dict) and "momento" in d[0]:
            return d
        return [x for e in d for x in _registros(e)]
    if isinstance(d, dict):
        return [x for v in d.values() if isinstance(v, (list, dict)) for x in _registros(v)]
    return []


def _num(v) -> float | None:
    try:
        x = float(str(v).replace(",", "."))
        return None if x != x or x <= -999 else x
    except (TypeError, ValueError):
        return None


def _texto(v):
    """La DMC envía algunos nombres codificados dos veces ('VicuÃ±a'): se deshace si corresponde."""
    if not isinstance(v, str) or "Ã" not in v:
        return v
    try:
        return v.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return v


def estaciones_region(datos: dict) -> list[dict]:
    """Estaciones de la Región de Coquimbo (por nombre de región o, si no viene, por latitud)."""
    f = C.FUENTES["dmc"]
    lista = []
    for e in (datos.get("datosEstacion") or datos.get("estaciones") or []) if isinstance(datos, dict) else []:
        if not isinstance(e, dict):
            continue
        lat, lon = _num(e.get("latitud")), _num(e.get("longitud"))
        reg = str(e.get("NombreRegion") or e.get("nombreRegion") or "")
        if (f["region"].lower() in reg.lower()) or (not reg and lat is not None and f["lat_min"] <= lat <= f["lat_max"]):
            lista.append({"codigo": str(e.get("codigoNacional")), "nombre": _texto(e.get("nombreEstacion")), "lat": lat, "lon": lon,
                          "altura_m": _num(e.get("altura"))})
    return lista


def serie_horaria(registros: list[dict]) -> dict:
    """{'lluvia': {epoch_hora: mm}, 'temp': {epoch_hora: °C}, 'resolucion_lluvia': 'minuto' | '6 h' | None}."""
    puntos = []
    for r in registros:
        try:
            t = datetime.fromisoformat(str(r["momento"]).replace("Z", "")).replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
        puntos.append((t, r))
    puntos.sort(key=lambda x: x[0])
    temp, lluvia = defaultdict(list), defaultdict(float)
    paso = min((b[0] - a[0] for a, b in zip(puntos, puntos[1:]) if b[0] > a[0]), default=None)
    resol = None
    for t, r in puntos:
        h = t // 3600 * 3600
        tv = _num(r.get("temperatura02Mts")) if _num(r.get("temperatura02Mts")) is not None else _num(r.get("temperatura"))
        if tv is not None:
            temp[h].append(tv)
    if paso is not None and paso <= 90:                       # registro minuto a minuto: se suma el agua del minuto
        resol = "minuto"
        for t, r in puntos:
            v = _num(r.get("aguaCaidaDelMinuto"))
            if v is not None:
                lluvia[t // 3600 * 3600] += v
    else:                                                     # cada 15 min: el acumulado de 6 h, repartido en sus 6 horas
        vistos = set()
        for t, r in puntos:
            v = _num(r.get("aguaCaida6Horas"))
            dt = datetime.fromtimestamp(t, timezone.utc)
            if v is None or dt.hour % 6 or dt.minute:
                continue
            if t in vistos:
                continue
            vistos.add(t)
            resol = "6 h"
            for k in range(6):
                lluvia[t - 3600 * (k + 1)] += v / 6
    return {"lluvia": dict(lluvia), "temp": {h: sum(v) / len(v) for h, v in temp.items()}, "resolucion_lluvia": resol}


def probar() -> dict:
    try:
        d = _pedir(C.FUENTES["dmc"]["estaciones"], _cred())
        n = len(estaciones_region(d))
        return {"ok": True, "mensaje": f"clave aceptada: {n} estaciones automáticas DMC en la Región de Coquimbo"}
    except SinClave as e:
        return {"ok": False, "mensaje": str(e)}
    except ClaveRechazada as e:
        return {"ok": False, "mensaje": f"la DMC rechazó la clave: {e}"}
    except Exception as e:
        return {"ok": False, "mensaje": f"sin conexión con la DMC: {type(e).__name__}: {e}"}


def descargar(refrescar: bool = False) -> dict:
    """Estaciones de la región y sus datos en los meses de cada evento real. Escribe datos/fuentes/estado.json."""
    res = {"dmc": {"t": time.time(), "ok": False}}
    try:
        cred = _cred()
        est = estaciones_region(_pedir(C.FUENTES["dmc"]["estaciones"], cred, "estaciones.json", refrescar))
        meses = sorted({(int(e["desde"][:4]), int(e["desde"][5:7])) for e in EVENTOS} |
                       {(int(e["hasta"][:4]), int(e["hasta"][5:7])) for e in EVENTOS})
        series, fallos = 0, []
        for s in est:
            for anio, mes in meses:
                ruta = C.FUENTES["dmc"]["datos_mes"].format(codigo=s["codigo"], anio=anio, mes=mes)
                try:
                    d = _pedir(ruta, cred, f"datos_{s['codigo']}_{anio}-{mes:02d}.json", refrescar)
                    if _registros(d):
                        series += 1
                except ClaveRechazada:
                    raise
                except Exception as e:
                    fallos.append(f"{s['codigo']} {anio}-{mes:02d}: {type(e).__name__}")
                time.sleep(0.5)                                 # cortesía con el servicio
        res["dmc"] = {"t": time.time(), "ok": True, "estaciones": len(est), "series_mes": series, "fallos": fallos[:20],
                      "meses": [f"{a}-{m:02d}" for a, m in meses]}
        (DIR_DMC / "estaciones_region.json").write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    except (SinClave, ClaveRechazada) as e:
        res["dmc"]["mensaje"] = str(e)
    except Exception as e:
        res["dmc"]["mensaje"] = f"sin conexión con la DMC: {type(e).__name__}: {e}"
    DIR.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def estaciones_descargadas() -> list[dict]:
    """Estaciones DMC ya descargadas (sin red)."""
    try:
        return json.loads((DIR_DMC / "estaciones_region.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def serie_evento(codigo: str, desde: str, hasta: str) -> dict:
    """Serie horaria de una estación DMC entre dos fechas, desde la caché."""
    d0, d1 = datetime.fromisoformat(desde), datetime.fromisoformat(hasta)
    regs = []
    a, m = d0.year, d0.month
    while (a, m) <= (d1.year, d1.month):
        try:
            regs += _registros(json.loads((DIR_DMC / f"datos_{codigo}_{a}-{m:02d}.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    s = serie_horaria(regs)
    t0 = d0.replace(tzinfo=timezone.utc).timestamp()
    t1 = d1.replace(tzinfo=timezone.utc).timestamp() + 86400
    s["lluvia"] = {k: v for k, v in s["lluvia"].items() if t0 <= k < t1}
    s["temp"] = {k: v for k, v in s["temp"].items() if t0 <= k < t1}
    return s


def estado_fuentes() -> dict:
    """Qué fuente está conectada (para el panel y la API). Nunca incluye claves ni el usuario."""
    try:
        ultima = json.loads(ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ultima = {}
    cred = CR.estado()
    dmc = ultima.get("dmc", {})
    return {"fuentes": [
        {"id": "dmc", "nombre": "DMC (Dirección Meteorológica de Chile)", "tipo": "con clave",
         "estado": "conectada" if dmc.get("ok") else ("con clave, sin descargar" if cred["dmc"]["configurada"] else "falta la clave"),
         "clave": cred["dmc"], "ultima_descarga": dmc.get("t"), "detalle": {k: dmc[k] for k in ("estaciones", "series_mes", "meses") if k in dmc},
         "mensaje": dmc.get("mensaje"), "enlace": "https://climatologia.meteochile.gob.cl"},
        {"id": "ceaza", "nombre": "CEAZA-Met", "tipo": "abierta", "estado": "conectada (sin clave)",
         "enlace": "https://www.ceazamet.cl"},
        {"id": "open_meteo", "nombre": "Open-Meteo (pronóstico, ERA5, cotas)", "tipo": "abierta",
         "estado": "conectada" + (" (plan comercial)" if cred["open_meteo"]["configurada"] else " (sin clave)"),
         "enlace": "https://open-meteo.com"},
        {"id": "dga", "nombre": "DGA (caudales, BNA Consultas)", "tipo": "descarga manual", "estado": "descarga manual",
         "enlace": "https://snia.mop.gob.cl/BNAConsultas/reportes"},
        {"id": "cr2", "nombre": "CR2 (Explorador climático)", "tipo": "descarga manual", "estado": "descarga manual",
         "enlace": "https://explorador.cr2.cl"},
        {"id": "sernageomin", "nombre": "SERNAGEOMIN (catastro de remociones en masa)", "tipo": "abierta",
         "estado": "conectada" if (C.DATOS / "eventos_reales" / "catastro_sernageomin.geojson").exists() else "sin conexión desde este equipo",
         "enlace": "https://sdngsig.sernageomin.cl/gissdng/rest/services/Remociones_en_masa_Chile/Remociones_en_Masa_Chile/MapServer"},
    ]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--crear", action="store_true", help="crea credenciales.json desde la plantilla")
    ap.add_argument("--probar", action="store_true", help="comprueba la clave de la DMC")
    ap.add_argument("--refrescar", action="store_true", help="vuelve a pedir lo que ya está en caché")
    a = ap.parse_args()
    if a.crear:
        print(f"creado {CR.ARCHIVO}: pega ahí tu usuario y token" if CR.crear_desde_plantilla() else f"{CR.ARCHIVO} ya existe")
        return
    for f, e in CR.estado(con_usuario=True).items():
        print(f"{f}: " + (f"clave configurada ({e['origen']}, {e['clave']})" if e["configurada"] else "sin clave"))
    if a.probar:
        print(probar()["mensaje"])
        return
    r = descargar(a.refrescar)["dmc"]
    print(f"DMC: {r.get('estaciones', 0)} estaciones, {r.get('series_mes', 0)} series mensuales" if r["ok"] else f"DMC: {r['mensaje']}")


if __name__ == "__main__":
    main()
