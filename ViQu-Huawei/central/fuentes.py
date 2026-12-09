"""Salud de las fuentes externas para el visualizador (rol Analista) e isoterma 0 °C.

Principio: nunca fingir un conector. Cada fuente declara qué es de verdad:
  * en_vivo        el servidor la consulta y respondió hace poco;
  * referencia     se usa como dato histórico o descarga manual, sin enlace en vivo;
  * caida          debería responder y no lo hace;
  * sin_configurar falta la credencial.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import config as C
from comun import almacen
from comun.archivos import leer_json

CACHE_ISO = C.DATOS / "fuentes" / "isoterma.json"
TTL_ISO_S = 3600
URL_OPEN_METEO = "https://api.open-meteo.com/v1/forecast"


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _cabecera() -> tuple[float, float]:
    n = next((d for d in C.NODOS.values() if d.get("posicion") == "cabecera"), None)
    return (n["lat"], n["lon"]) if n else (-29.85, -71.12)


def isoterma(forzar: bool = False) -> dict:
    """Cota de la isoterma 0 °C de la hora actual (Open-Meteo `freezing_level_height`, modelo, no medición), con
    caché de 1 h. Sin red devuelve el último valor guardado con su hora, o None."""
    previo = leer_json(CACHE_ISO) if CACHE_ISO.exists() else {}
    if not forzar and previo.get("consultado") and time.time() - previo["consultado"] < TTL_ISO_S:
        return previo
    lat, lon = _cabecera()
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "hourly": "freezing_level_height,precipitation",
                                "forecast_days": 2, "timezone": "UTC"})
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{URL_OPEN_METEO}?{q}",
                                                           headers={"User-Agent": "viqu/1.0"}), timeout=8) as r:
            d = json.loads(r.read().decode("utf-8"))
        horas, cotas = d["hourly"]["time"], d["hourly"]["freezing_level_height"]
        i = max(0, min(len(horas) - 1, _ahora().hour))
        lluvia = [x or 0 for x in d["hourly"].get("precipitation", [])[i:i + 6]]
        serie = [[datetime.fromisoformat(h).replace(tzinfo=timezone.utc).timestamp(), z]
                 for h, z in zip(horas, cotas) if z is not None]
        nuevo = {"consultado": time.time(), "ok": True, "hora": horas[i] + ":00+00:00", "cota_m": cotas[i],
                 "lluvia_6h_mm": round(sum(lluvia), 1) if lluvia else None, "serie": serie, "error": None}
    except Exception as e:                                         # noqa: BLE001 — servicio externo
        nuevo = {**previo, "ok": False, "error": str(e)[:200], "intento": time.time()}
        nuevo.setdefault("consultado", 0)
    CACHE_ISO.parent.mkdir(parents=True, exist_ok=True)
    CACHE_ISO.write_text(json.dumps(nuevo), encoding="utf-8")
    return nuevo


def isoterma_para_borde() -> dict | None:
    """Pronóstico de isoterma que la central baja al gateway en la respuesta de cada envío (gateway/reenvio.py).
    Solo lee la caché (no consulta a Open-Meteo dentro de la respuesta): la refresca el ciclo Oro (central/oro.py).
    None si no hay serie: el gateway usa entonces su isoterma conservadora."""
    try:
        d = leer_json(CACHE_ISO) if CACHE_ISO.exists() else {}
    except Exception:                                              # noqa: BLE001 — la bajada nunca frena la recepción
        return None
    serie = d.get("serie") if isinstance(d, dict) else None
    if not serie:
        return None
    return {"serie": serie[-C.ISOTERMA_OPERACION["max_horas"]:], "consultado": d.get("consultado"),
            "fuente": "Open-Meteo freezing_level_height (modelo, no medición)"}


# ------------------------------------------------------------------------------------------------- conexiones en vivo
def _cache(nombre: str, ttl_s: float, fn) -> dict:
    """Consulta externa con caché en disco: si falla, devuelve el último valor bueno marcado ok=False."""
    from comun import cache
    ruta = C.DATOS / "fuentes" / f"{nombre}.json"
    previo = leer_json(ruta) if ruta.exists() else {}
    compartido = cache.leer(f"fuente:{nombre}")           # Redis (DCS) si está: lo consultó otro proceso
    if compartido and compartido.get("consultado", 0) > previo.get("consultado", 0):
        previo = compartido
    if previo.get("consultado") and time.time() - previo["consultado"] < ttl_s:
        return previo
    try:
        nuevo = {**fn(), "consultado": time.time(), "ok": True, "error": None}
    except Exception as e:                                         # noqa: BLE001 — servicio externo
        nuevo = {**previo, "ok": False, "error": f"{type(e).__name__}: {e}"[:200], "consultado": time.time()}
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(nuevo, ensure_ascii=False, default=str), encoding="utf-8")
    cache.poner(f"fuente:{nombre}", nuevo, ttl_s=max(ttl_s * 4, 3600))
    return nuevo


def _get_json(url: str, timeout: float = 15):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (viqu/1.0)"}),
                                timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def dmc_reciente() -> dict:
    """Lluvia de la EMA de la DMC más cercana a la cabecera (getDatosRecientesEma, 12 h). Requiere el token de la DMC."""
    def pedir():
        import math

        from herramientas import descargar_fuentes as D
        cred = D._cred()
        est = D.estaciones_region(D._pedir(C.FUENTES["dmc"]["estaciones"], cred, cache="dmc_estaciones.json"))
        lat0, lon0 = _cabecera()
        est.sort(key=lambda e: math.hypot((e["lat"] or 0) - lat0, (e["lon"] or 0) - lon0))
        e = est[0]
        d = D._pedir(f"getDatosRecientesEma/{e['codigo']}", cred)
        reg = (d.get("datosEstaciones") or {}).get("datos") or []
        u = reg[0] if reg else {}
        mm = lambda v: float(str(v).split()[0]) if v not in (None, "") else None   # noqa: E731 — «0.2 mm»
        return {"estacion": e["codigo"], "nombre": e["nombre"],
                "distancia_km": round(math.hypot(e["lat"] - lat0, (e["lon"] - lon0) * math.cos(math.radians(lat0))) * 111, 1),
                "momento": (u.get("momento") or "").replace(" ", "T") + "+00:00" if u.get("momento") else None,
                "lluvia_6h_mm": mm(u.get("aguaCaida6Horas")), "lluvia_24h_mm": mm(u.get("aguaCaida24Horas"))}
    return _cache("dmc_reciente", 600, pedir)


def glofas() -> dict:
    """Caudal simulado del río en la desembocadura (GloFAS v4 vía Open-Meteo Flood API, sin clave). Escala de río."""
    def pedir():
        s = None
        try:
            from central import geo
            s = geo.sitio()["quebrada"]["cauce"][0]
        except Exception:                                          # noqa: BLE001
            pass
        lat, lon = (s["lat"], s["lon"]) if s else (-29.906, -71.19)
        d = _get_json("https://flood-api.open-meteo.com/v1/flood?" + urllib.parse.urlencode(
            {"latitude": lat, "longitude": lon, "daily": "river_discharge", "forecast_days": 7}))
        return {"dias": d["daily"]["time"], "caudal_m3s": d["daily"]["river_discharge"],
                "celda": [d.get("latitude"), d.get("longitude")]}
    return _cache("glofas", 6 * 3600, pedir)


def gdacs_chile() -> dict:
    """Inundaciones vigentes en Chile según GDACS (RSS de 7 días)."""
    def pedir():
        import xml.etree.ElementTree as ET
        with urllib.request.urlopen(urllib.request.Request("https://www.gdacs.org/xml/rss_fl_7d.xml",
                                                           headers={"User-Agent": "Mozilla/5.0 (viqu/1.0)"}), timeout=20) as r:
            raiz = ET.fromstring(r.read())
        ns = {"gdacs": "http://www.gdacs.org"}
        eventos = []
        for it in raiz.iter("item"):
            pais = (it.findtext("gdacs:country", default="", namespaces=ns) or "")
            if "chile" in pais.lower():
                eventos.append({"titulo": it.findtext("title"), "nivel": it.findtext("gdacs:alertlevel", namespaces=ns),
                                "desde": it.findtext("gdacs:fromdate", namespaces=ns), "enlace": it.findtext("link")})
        return {"eventos": eventos}
    return _cache("gdacs", 3600, pedir)


def catalogo() -> dict:
    """Catálogo investigado (geo/catalogo_fuentes.json) con el estado en vivo de las conectadas."""
    try:
        cat = json.loads((C.GEO / "catalogo_fuentes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cat = {"fuentes": []}
    vivo = {f["id"]: f for f in listar()}
    for f in cat["fuentes"]:
        v = vivo.get(f["id"]) or vivo.get({"open_meteo": "open-meteo"}.get(f["id"], ""))
        if v:
            f["estado_vivo"] = v["estado"]
            f["detalle_vivo"] = v["detalle"]
    return cat


def _max_ts(sql: str):
    try:
        v = almacen.filas(sql)
        return next(iter(v[0].values()), None) if v else None
    except Exception:                                              # noqa: BLE001 — tabla ausente en una base nueva
        return None


def _edad(ts) -> float | None:
    if ts is None:
        return None
    if isinstance(ts, str):
        ts = datetime.fromisoformat(ts)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return round((_ahora() - ts).total_seconds(), 1)


def listar() -> list[dict]:
    out = []
    # CEAZA-Met: en vivo solo si la corrida 1:1 la está consultando (simulacion/clima_vivo.py)
    terreno = leer_json(C.DIR_VIVO / "terreno.json") if (C.DIR_VIVO / "terreno.json").exists() else {}
    hist = _max_ts("SELECT max(ts) FROM historico.lluvia_horaria")
    if terreno.get("modo") == "real" and not terreno.get("detenido") and not terreno.get("clima_error"):
        out.append({"id": "ceaza", "nombre": "CEAZA-Met", "tipo": "telemetria", "estado": "en_vivo",
                    "ultimo_dato": None, "edad_s": None, "url": "https://www.ceazamet.cl",
                    "detalle": "Lluvia de las estaciones más cercanas a cada sensor (corrida 1:1)."})
    else:
        out.append({"id": "ceaza", "nombre": "CEAZA-Met", "tipo": "telemetria",
                    "estado": "caida" if terreno.get("clima_error") else "referencia",
                    "ultimo_dato": hist, "edad_s": _edad(hist), "url": "https://www.ceazamet.cl",
                    "detalle": terreno.get("clima_error") or "Descarga histórica de 67 estaciones (análisis y "
                    "entrenamiento). En vivo solo en la corrida 1:1."})
    iso = isoterma()
    out.append({"id": "open-meteo", "nombre": "Open-Meteo", "tipo": "modelo",
                "estado": "en_vivo" if iso.get("ok") else "caida",
                "ultimo_dato": iso.get("hora"), "edad_s": _edad(iso.get("hora")) if iso.get("hora") else None,
                "url": "https://open-meteo.com",
                "detalle": ("Isoterma 0 °C (modelo, no medición): " + (f"{iso['cota_m']:.0f} m" if iso.get("cota_m")
                            is not None else "sin dato")) + ("" if iso.get("ok") else f" · error: {iso.get('error')}")})
    iso_ll = iso.get("lluvia_6h_mm")
    if iso_ll is not None:
        out[-1]["detalle"] += f" · lluvia pronosticada 6 h: {iso_ll} mm"
    g = glofas()
    out.append({"id": "glofas", "nombre": "GloFAS (Copernicus) vía Open-Meteo", "tipo": "modelo",
                "estado": "en_vivo" if g.get("ok") else "caida", "ultimo_dato": (g.get("dias") or [None])[0],
                "edad_s": None, "url": "https://open-meteo.com/en/docs/flood-api",
                "detalle": ("Caudal simulado del río en la desembocadura: " + ", ".join(
                    f"{q:.1f}" for q in (g.get("caudal_m3s") or [])[:3]) + " m³/s (hoy y 2 días; escala de río, no de "
                    "quebrada)") if g.get("caudal_m3s") else f"sin dato: {g.get('error')}"})
    gd = gdacs_chile()
    out.append({"id": "gdacs", "nombre": "GDACS (ONU / CE)", "tipo": "referencia",
                "estado": "en_vivo" if gd.get("ok") else "caida", "url": "https://www.gdacs.org",
                "detalle": (f"{len(gd.get('eventos', []))} inundación(es) en Chile en 7 días"
                            + (": " + "; ".join(e["titulo"] or "" for e in gd["eventos"][:2]) if gd.get("eventos") else ""))
                if gd.get("ok") else f"sin dato: {gd.get('error')}"})
    out.append({"id": "prommra", "nombre": "PROMMRA (ULS)", "tipo": "reportes", "estado": "referencia",
                "url": "https://prommra.cl",
                "detalle": "Reportes públicos de volumen de embalses y visores ArcGIS de las cuencas. No publica "
                "telemetría de quebradas: se cita como contexto hídrico regional."})
    dga = _max_ts("SELECT max(ts) FROM historico.caudal_horario")
    out.append({"id": "dga", "nombre": "DGA", "tipo": "referencia", "estado": "referencia",
                "ultimo_dato": dga, "edad_s": _edad(dga), "url": "https://snia.mop.gob.cl/BNAConsultas/reportes",
                "detalle": "Caudal y altura horarios por solicitud (BNA / Transparencia), carga manual con "
                "herramientas/descarga_dga.py. Sin API abierta."})
    from comun import credenciales
    try:
        dmc = credenciales.obtener("dmc") or {}
    except Exception:                                              # noqa: BLE001
        dmc = {}
    if dmc.get("token"):
        r = dmc_reciente()
        out.append({"id": "dmc", "nombre": "DMC · EMA", "tipo": "telemetria",
                    "estado": "en_vivo" if r.get("ok") else "caida", "ultimo_dato": r.get("momento"),
                    "edad_s": _edad(r.get("momento")) if r.get("momento") else None,
                    "url": "https://climatologia.meteochile.gob.cl",
                    "detalle": (f"EMA {r.get('nombre')} ({r.get('distancia_km')} km de la cabecera): lluvia 6 h "
                                f"{r.get('lluvia_6h_mm')} mm, 24 h {r.get('lluvia_24h_mm')} mm")
                    if r.get("ok") else f"sin dato: {r.get('error')}"})
    else:
        out.append({"id": "dmc", "nombre": "DMC · EMA", "tipo": "telemetria", "estado": "sin_configurar",
                    "url": "https://climatologia.meteochile.gob.cl",
                    "detalle": "Falta el token de la DMC (credenciales.json → dmc)."})
    out.append({"id": "senapred", "nombre": "SENAPRED", "tipo": "referencia", "estado": "referencia",
                "url": "https://senapred.cl",
                "detalle": "Sin API pública. Se aplica su nomenclatura de alertas (temprana preventiva, amarilla, "
                "roja) al semáforo de ViQu."})
    for f in out:
        f.setdefault("ultimo_dato", None)
        f.setdefault("edad_s", None)
    return out
