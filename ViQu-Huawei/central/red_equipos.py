"""Monitoreo y análisis (vistas Analista y Tesista): lo que en prototipo_crea era la capa «Red y equipos».

  vivo()            simulación en vivo por equipo: cada nodo con lo que mide de verdad el simulador, lo que llegó al
                    sistema (Plata: crudo y Kalman) y su estado en el gateway; el gateway, el enlace troncal y la
                    central. Lo pide la vista cada 2 s.
  topologia()       equipos de la fase, rutas, enlaces con su perfil de terreno, radio por equipo (gold_red) y la pila
                    de comunicación.
  tramas()          últimas tramas de Bronce para el decodificador.
  decodificar(hex)  desglose byte a byte de una trama de 24 B, con flags y MAC verificado con la clave del nodo.
  documento(n)      el manual de la trama (docs/TRAMA.md) o las conexiones físicas (docs/HARDWARE.md) con las piezas.
  camino()          el camino del dato por toda la app, con la salud de cada etapa (modelo de monitoreo) y el recorrido
                    de la última trama con su latencia en cada paso.

Solo lectura: nada de esto cambia la simulación ni la base.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import config as C
from comun import almacen
from comun import telemetria as T


def _filas(sql: str, p=()) -> list[dict]:
    try:
        return almacen.filas(sql, p)
    except Exception:                                              # noqa: BLE001 — sin base se informa vacío
        return []


def _iso(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v, timezone.utc).isoformat()
    return v.isoformat() if hasattr(v, "isoformat") else str(v)


def _nombre(nid: int, n: dict | None = None) -> str:
    return C.NODOS.get(nid, {}).get("nombre") or (n or {}).get("nombre") or f"N{nid:02d}"


def _ruta(nid: int) -> list[str]:
    via = C.NODOS.get(nid, {}).get("via") or []
    return [f"N{nid:02d}", *(f"N{x:02d}" for x in via if x), "gateway"]


def _piezas(lista) -> list[dict]:
    return [{"funcion": f, "componente": c, "precio_clp": p, "vida_anios": v, "fuente": fu} for f, c, p, v, fu in lista]


def piezas() -> dict:
    from central import costos as K
    return {"sensor": _piezas(K.SENSOR), "repetidor": _piezas(K.REPETIDOR), "gateway": _piezas(K.GATEWAY_PILOTO)}


# ------------------------------------------------------------------------------------------------- simulación en vivo
def _medido(ids: list[int], n: int = 90) -> dict[int, list[dict]]:
    """Las últimas lecturas de Plata de cada sensor: lo que el sistema recibió (crudo) y lo que estimó (Kalman)."""
    out: dict[int, list[dict]] = {}
    for nid in ids:
        f = _filas('SELECT ts, nivel_crudo_cm, nivel_kf, lluvia_mm, humedad_pct, atipico FROM silver_lecturas '
                   'WHERE node_id = ? ORDER BY ts DESC LIMIT ?', [nid, n])
        out[nid] = [{"ts": _iso(r["ts"]), "crudo": r["nivel_crudo_cm"], "kalman": r["nivel_kf"],
                     "lluvia_mm": r["lluvia_mm"], "humedad_pct": r["humedad_pct"], "atipico": bool(r["atipico"])}
                    for r in reversed(f)]
    return out


def vivo() -> dict:
    from simulacion import control
    e = control.estado()
    t, cen = e.get("terreno") or {}, e.get("central") or {}
    nodos = []
    for k, n in (t.get("nodos") or {}).items():
        nid = int(k)
        cfg = C.NODOS.get(nid, {})
        u = n.get("ultimo") or {}
        nodos.append({
            "id": nid, "nombre": _nombre(nid, n), "rol": n.get("rol"), "apagado": bool(n.get("apagado")),
            "soc": n.get("soc"), "seq": n.get("seq"), "modo_rapido": bool(n.get("modo_rapido")),
            "estado_gateway": n.get("estado_gateway"), "cable_cortado": bool(n.get("cable_cortado")),
            "falla_radar": bool(n.get("falla_radar")), "real": n.get("real"),
            "ultimo": {"t": _iso(u.get("t")), "seq": u.get("seq"), "bateria_mv": u.get("bateria_mv"),
                       "entregado": u.get("entregado"), "rssi_dbm": u.get("rssi_dbm"), "flags": u.get("flags")} if u else None,
            "config": {"altura_sensor_cm": cfg.get("altura_sensor_cm"), "quebrada": cfg.get("quebrada"),
                       "posicion": cfg.get("posicion"), "km_cauce": cfg.get("km_cauce"), "cota_m": cfg.get("cota_m"),
                       "lat": cfg.get("lat"), "lon": cfg.get("lon"), "ilustrativo": bool(cfg.get("ilustrativo")),
                       "ruta": _ruta(nid)}})
    nodos.sort(key=lambda x: (x["rol"] != "sensor", x["id"]))
    sensores = [x["id"] for x in nodos if x["rol"] == "sensor"]
    return {
        "activa": bool(e.get("activa")), "sana": bool(e.get("sana")), "caidos": list(e.get("caidos") or []),
        "modo": t.get("modo"), "situacion": t.get("situacion_nombre"), "terreno": t.get("terreno"),
        "terreno_texto": t.get("terreno_texto"), "factor": t.get("factor"), "pausa": bool(t.get("pausa")),
        "progreso": t.get("progreso"), "inicio": _iso(t.get("inicio")), "fin": _iso(t.get("fin")),
        "t_virtual": _iso(t.get("t_virtual")), "aluviones": [_iso(a) for a in t.get("aluviones") or []],
        "info": t.get("info") if t.get("modo") in ("real", "catastrofe") else None,
        "nodos": nodos, "gateway": t.get("gateway"), "enlace": t.get("central"),
        "central": {k: cen.get(k) for k in ("ciclo", "ultimo", "error", "tiempos_s", "bronze_vivo", "vivo")},
        "medido": _medido(sensores),
        "umbrales": {"amarillo_cm": C.ALERTA["amarillo"]["nivel_cm"], "rojo_cm": C.ALERTA["rojo"]["nivel_cm"]},
        "fase": {"id": C.FASE_RED, **C.FASES.get(C.FASE_RED, {})},
        "piezas": piezas(),
    }


# ------------------------------------------------------------------------------------------------- topología
PILA = [
    {"equipo": "Nodo sensor", "aplicacion": "NodoApp: mide y arma la trama de 24 B",
     "reticulum": "microReticulum · destino SINGLE hacia edgeiot.telemetria · sin transporte",
     "interfaz": "LoRaRadioInterface (RadioLib, SX1262, formato RNode)", "energia": "powerTimer + LiFePO4 6 Ah"},
    {"equipo": "Repetidor", "aplicacion": "latido cada 15 min (FLAG_REPETIDOR)",
     "reticulum": "microReticulum con transporte: reenvía sin descifrar", "interfaz": "LoRaRadioInterface",
     "energia": "LiFePO4 12 Ah + panel 10 W (escucha siempre)"},
    {"equipo": "Gateway", "aplicacion": "ingesta (MAC, seq) → capa crítica → Bronce local y cola",
     "reticulum": "RNS 1.x en Python · destino edgeiot.telemetria (PROVE_APP)",
     "interfaz": "RNodeInterface (T-Beam por USB); a la central, cola por HTTPS con mTLS 1.3 · Iridium SBD de respaldo",
     "energia": "red + LiFePO4"},
    {"equipo": "Central", "aplicacion": "Bronce → Plata → Oro, modelo y ViQu; PostgreSQL (la única base)",
     "reticulum": "no lo usa", "interfaz": "API HTTPS con mTLS 1.3 (POST /central/bronze)", "energia": "red de la sede"},
]


def _sitio() -> dict:
    ruta = C.RAIZ / "geo" / "sitio.json"
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _etiqueta(eid) -> str:
    eid = int(eid)
    if eid == 0:
        return "Gateway"
    if eid < 0:
        return "Central"
    return f"N{eid:02d}"


def _perfil(p, n: int = 160):
    """Perfil del enlace (km, terreno_m, linea_m, fresnel_inf_m) reducido a ≤ n puntos: la vista solo lo dibuja."""
    if not isinstance(p, list) or not p:
        return None
    return p[::max(1, len(p) // n)]


def radios() -> dict[int, dict]:
    return {int(r["node_id"]): {"rssi": r["rssi_medio_dbm"], "snr": r["snr_medio_db"], "saltos": r["saltos"],
                                "pdr": r["pdr_pct"], "bateria_mv": r["bateria_ultima_mv"], "tramas": r["tramas_unicas"],
                                "lat_p50_s": r["latencia_p50_s"], "ultima": _iso(r["ts_ultima"])}
            for r in _filas("SELECT * FROM gold_red")}


def topologia() -> dict:
    si = _sitio()
    rad = radios()
    equipos = [{"id": nid, "nombre": cfg["nombre"], "rol": cfg["rol"], "via": [x for x in cfg.get("via") or []],
                "via_respaldo": cfg.get("via_respaldo"), "quebrada": cfg.get("quebrada"),
                "cliente": cfg.get("cliente", "publico"), "ilustrativo": bool(cfg.get("ilustrativo")),
                "cota_m": cfg.get("cota_m"), "lat": cfg.get("lat"), "lon": cfg.get("lon"), "radio": rad.get(nid)}
               for nid, cfg in sorted(C.NODOS.items())]
    eq = si.get("equipos", {})

    def nombre(x) -> str:
        return (eq.get(str(x)) or {}).get("nombre", _etiqueta(x)).split(" (")[0]
    enlaces = [{"a": int(e["a"]), "b": int(e["b"]), "nombre": f"{nombre(e['a'])} – {nombre(e['b'])}",
                "d_km": e.get("d_km"), "perdida_db": e.get("perdida_db"), "margen_db": e.get("margen_db"),
                "despeje_fresnel": e.get("despeje_fresnel"), "linea_de_vista": e.get("linea_de_vista"),
                "usado": bool(e.get("usado")), "perfil": _perfil(e.get("perfil"))}
               for e in si.get("enlaces", [])]
    p = C.LORA
    return {"fase": {"id": C.FASE_RED, **C.FASES.get(C.FASE_RED, {})}, "equipos": equipos, "enlaces": enlaces,
            "pila": PILA,
            "radio": {"frecuencia_mhz": p["frecuencia_mhz"], "ancho_banda_khz": p["ancho_banda_khz"], "sf": p["sf"],
                      "cr": p["cr"], "potencia_dbm": p["potencia_dbm"], "ganancia_antena_dbi": p.get("ganancia_antena_dbi"),
                      "pire_dbm": round(C.pire_dbm(), 1), "pire_max_dbm": C.NORMA_RADIO.get("pire_max_dbm"),
                      "margen_min_db": C.RED.get("margen_min_db")},
            "gateway": {"nombre": (si.get("equipos", {}).get("0") or {}).get("nombre", "Gateway Edge")}}


# ------------------------------------------------------------------------------------------------- trama
COLORES = {"node_id": "acento", "seq": "sim", "timestamp": "verde", "bateria": "amarillo", "distancia": "tierra",
           "lluvia": "agua", "humedad": "acento-2", "flags": "rojo", "mac": "gris"}


def tramas(n: int = 120) -> list[dict]:
    return [{"node_id": r["node_id"], "seq": r["seq"], "rx": _iso(r["rx"]), "flags": r["flags_txt"] or "",
             "rssi_dbm": r["rssi_dbm"], "hex": r["payload_hex"]}
            for r in _filas("SELECT node_id, seq, rx, flags_txt, rssi_dbm, payload_hex FROM bronze_trama "
                            "ORDER BY rx DESC LIMIT ?", [min(int(n), 500)])]


def decodificar(hexa: str) -> dict:
    """Desglose de una trama. ValueError si no son 24 B en hexadecimal."""
    try:
        msg = bytes.fromhex(hexa.replace(" ", "").strip())
    except ValueError as ex:
        raise ValueError("no es hexadecimal") from ex
    try:
        nid = T.node_id_de(msg)
        clave = T.derivar_clave_nodo(bytes.fromhex(C.CLAVE_MAESTRA_HEX), nid) if nid in C.NODOS else None
        d = T.desglose(msg, clave)
    except T.MensajeInvalido as ex:
        raise ValueError(str(ex)) from ex
    for c in d["campos"]:
        c["color"] = COLORES.get(c["campo"], "gris")
    return {"node_id": nid, "registrado": nid in C.NODOS, "nombre": C.NODOS.get(nid, {}).get("nombre"),
            "hex": msg.hex(), **d,
            "aire": {"reticulum_b": T.bytes_reticulum(), "via_repetidor_b": T.bytes_reticulum(via_transporte=True)}}


def documento(nombre: str) -> dict:
    archivo = {"trama": "TRAMA.md", "hardware": "HARDWARE.md"}[nombre]
    texto = (C.RAIZ / "docs" / archivo).read_text(encoding="utf-8")
    extra = {"piezas": piezas()} if nombre == "hardware" else {"colores": COLORES}
    return {"archivo": f"docs/{archivo}", "markdown": texto, **extra}


# ------------------------------------------------------------------------------------------------- camino del dato
def _edad(iso) -> float | None:
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(str(iso))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return round(time.time() - d.timestamp(), 1)


def _edad_txt(seg: float | None) -> str:
    if seg is None:
        return "—"
    if seg < 120:
        return f"{seg:.0f} s"
    if seg < 7200:
        return f"{seg / 60:.0f} min"
    return f"{seg / 3600:.1f} h" if seg < 172800 else f"{seg / 86400:.0f} d"


def _salud(ok: bool | None, aviso: bool = False) -> str:
    if ok is None:
        return "inactivo"
    return "falla" if not ok else ("aviso" if aviso else "ok")


def _recorrido() -> dict | None:
    """La última trama de Bronce siguiendo su camino: medición → gateway → central → Plata → Oro → previsión."""
    b = _filas("SELECT node_id, seq, ts, rx, recibido, saltos, via_node, rssi_dbm, snr_db, latencia_s, proc_ms, "
               "bytes_aire, flags_txt FROM bronze_trama ORDER BY rx DESC LIMIT 1")
    if not b:
        return None
    b = b[0]
    nid, seq = b["node_id"], b["seq"]
    s = _filas("SELECT ts, nivel_crudo_cm, nivel_kf, atipico, lectura_valida FROM silver_lecturas "
               "WHERE node_id = ? AND seq = ?", [nid, seq])
    # la ventana de 5 min que contiene la lectura (y la previsión hecha en esa ventana), no otra de otra corrida
    g = _filas("SELECT ts, nivel_cm, alerta, motivos FROM gold_serie_5min WHERE node_id = ? "
               "AND ts BETWEEN ? - interval '5 minutes' AND ? + interval '5 minutes' ORDER BY ts DESC LIMIT 1",
               [nid, b["ts"], b["ts"]])
    pr = _filas("SELECT ts, horizonte_min, nivel_pred_cm, alerta_roja FROM gold_predicciones WHERE node_id = ? "
                "AND ts BETWEEN ? - interval '5 minutes' AND ? + interval '10 minutes' ORDER BY ts, horizonte_min LIMIT 1",
                [nid, b["ts"], b["ts"]])
    pasos = [
        {"etapa": "Medición en el nodo", "ts": _iso(b["ts"]), "detalle": f"N{nid:02d} seq {seq} · {b['flags_txt'] or 'sin flags'}"},
        {"etapa": "Gateway (aire LoRa)", "ts": _iso(b["rx"]),
         "detalle": f"{b['saltos']} salto(s) · RSSI {b['rssi_dbm']} dBm · SNR {b['snr_db']} dB · {b['bytes_aire']} B en el aire · "
                    f"verificación {b['proc_ms']} ms"},
        {"etapa": "Central (Bronce)", "ts": _iso(b["recibido"]), "detalle": "POST /central/bronze · clave node_id+seq"},
    ]
    if s:
        pasos.append({"etapa": "Plata", "ts": _iso(s[0]["ts"]),
                      "detalle": f"crudo {s[0]['nivel_crudo_cm']} cm → Kalman {round(s[0]['nivel_kf'] or 0, 1)} cm"
                                 + (" · atípico" if s[0]["atipico"] else "")})
    if g:
        pasos.append({"etapa": "Oro (serie 5 min)", "ts": _iso(g[0]["ts"]),
                      "detalle": f"nivel {round(g[0]['nivel_cm'] or 0, 1)} cm · alerta {g[0]['alerta']}"})
    if pr:
        pasos.append({"etapa": "Modelo (previsión)", "ts": _iso(pr[0]["ts"]),
                      "detalle": f"+{pr[0]['horizonte_min']} min → {round(pr[0]['nivel_pred_cm'] or 0, 1)} cm"})
    # ts, rx, Plata y Oro van en la hora del escenario; «recibido» es la hora real de la central (en una simulación
    # acelerada no se pueden restar). Se informa la demora solo entre horas del mismo reloj.
    base = datetime.fromisoformat(pasos[0]["ts"]).timestamp() if pasos[0]["ts"] else None
    for p in pasos:
        d = (datetime.fromisoformat(p["ts"]).timestamp() - base) if p["ts"] and base is not None else None
        p["reloj"] = "real" if p["etapa"].startswith("Central") else "escenario"
        p["desde_medicion_s"] = round(d, 1) if d is not None and p["reloj"] == "escenario" else None
    return {"node_id": nid, "seq": seq, "pasos": pasos}


def camino(app=None) -> dict:
    from central import oro
    from simulacion import control
    e = control.estado()
    t, cen = e.get("terreno") or {}, e.get("central") or {}
    g, enl = t.get("gateway") or {}, t.get("central") or {}
    activa = bool(e.get("activa"))
    nodos = t.get("nodos") or {}
    apagados = sum(1 for n in nodos.values() if n.get("apagado"))
    env = g.get("tramas_enviadas") or 0
    perd = g.get("perdidas_en_el_aire") or 0
    pdr_aire = round(100 * (1 - perd / env), 1) if env else None
    capas = {r["t"]: r for r in _filas(
        "SELECT 'bronce' AS t, count(*) AS n, max(recibido) AS u FROM bronze_trama UNION ALL "
        "SELECT 'plata', count(*), max(ts) FROM silver_lecturas UNION ALL "
        "SELECT 'oro', count(*), max(ts) FROM gold_serie_5min UNION ALL "
        "SELECT 'modelo', count(*), max(ts) FROM gold_predicciones")}
    t0 = time.perf_counter()
    try:
        est = oro.estado()
        err_estado = None
    except Exception as ex:                                        # noqa: BLE001
        est, err_estado = {}, str(ex)[:160]
    ms_estado = round((time.perf_counter() - t0) * 1000)
    ts = cen.get("tiempos_s") or {}
    sim = activa or None
    etapas = [
        {"id": "escenario", "nombre": "Escenario", "archivo": "simulacion/escenario.py · hidrologia.py",
         "que": "Lluvia → humedad del suelo → nivel del cauce (la «verdad» del terreno).",
         "salud": _salud(sim, bool(t.get("pausa"))),
         "metricas": [t.get("situacion_nombre") or "sin corrida", f"×{t.get('factor')}" if t.get("factor") else "—",
                      f"{round(100 * (t.get('progreso') or 0))} % del escenario"]},
        {"id": "nodos", "nombre": "Nodos (firmware)", "archivo": "simulacion/lote.py · firmware/src",
         "que": "Miden, deciden modo rápido y arman la trama de 24 B con seq y MAC.",
         "salud": _salud(sim and apagados < len(nodos), apagados > 0),
         "metricas": [f"{len(nodos)} equipos", f"{apagados} desconectados",
                      f"{sum(1 for n in nodos.values() if n.get('modo_rapido'))} en modo rápido"]},
        {"id": "aire", "nombre": "Aire LoRa / Reticulum", "archivo": "simulacion/medio_lora.py · red.py",
         "que": "915 MHz, SF10; pérdidas por terreno real y saltos por repetidores, cifrado de punta a punta.",
         "salud": _salud(sim and (pdr_aire is None or pdr_aire >= 80), pdr_aire is not None and pdr_aire < 95),
         "metricas": [f"{env} enviadas", f"{perd} perdidas", f"entrega {pdr_aire} %" if pdr_aire is not None else "—"]},
        {"id": "gateway", "nombre": "Gateway edge", "archivo": "gateway/ingesta.py · capa_critica.py",
         "que": "Verifica MAC y seq, Kalman + reglas → semáforo en < 1 ms sin Internet, registro firmado.",
         "salud": _salud(sim, (g.get("rechazados") or 0) > 0),
         "metricas": [f"{g.get('recibidos', 0)} aceptadas", f"{g.get('rechazados', 0)} rechazadas",
                      f"{g.get('duplicados', 0)} duplicadas", f"{g.get('alertas', 0)} alertas"]},
        {"id": "troncal", "nombre": "Troncal 4G / Iridium", "archivo": "gateway/reenvio.py · enlace.py",
         "que": "Almacenar y reenviar: cola persistente por HTTPS con mTLS; Iridium solo alertas y resúmenes.",
         "salud": _salud(sim and not (enl.get("sin_enlace") and enl.get("sin_satelite")),
                         bool(enl.get("sin_enlace")) or (enl.get("pendientes") or 0) > 20),
         "metricas": [enl.get("camino") or "—", f"{enl.get('pendientes', 0)} en cola", f"{enl.get('entregados', 0)} entregadas"]},
        {"id": "bronce", "nombre": "Bronce", "archivo": "central/carga.py",
         "que": "Cada trama tal como llegó; idempotente por node_id+seq.",
         "salud": _salud(bool(capas.get("bronce")),
                         (_edad(_iso((capas.get("bronce") or {}).get("u"))) or 0) > 900),
         "metricas": [f"{(capas.get('bronce') or {}).get('n', 0):,} filas".replace(",", "."),
                      f"edad {_edad_txt(_edad(_iso((capas.get('bronce') or {}).get('u'))))}"]},
        {"id": "plata", "nombre": "Plata", "archivo": "central/silver.py · comun/kalman.py",
         "que": "Rangos físicos, sin duplicados, Kalman y atípicos.",
         "salud": _salud(bool(capas.get("plata"))),
         "metricas": [f"{(capas.get('plata') or {}).get('n', 0):,} filas".replace(",", "."), f"{ts.get('silver', '—')} s por ciclo"]},
        {"id": "oro", "nombre": "Oro", "archivo": "central/gold.py · oro.py",
         "que": "Serie de 5 min, reglas con histéresis, cm/min, saturación y ETA.",
         "salud": _salud(bool(capas.get("oro"))),
         "metricas": [f"{(capas.get('oro') or {}).get('n', 0):,} filas".replace(",", "."), f"{ts.get('gold', '—')} s por ciclo"]},
        {"id": "modelo", "nombre": "Modelo", "archivo": "central/modelo.py · registro_modelos.py",
         "que": "XGBoost por horizonte (15–120 min) con banda y explicación SHAP.",
         "salud": _salud(bool(capas.get("modelo")), bool(cen.get("error"))),
         "metricas": [f"{(capas.get('modelo') or {}).get('n', 0):,} previsiones".replace(",", "."),
                      f"{ts.get('prediccion', '—')} s por ciclo"]},
        {"id": "api", "nombre": "API v1 + SSE", "archivo": "central/api_v1.py · contrato.py · seguridad.py",
         "que": "Contrato OpenAPI único; /estado se empuja por SSE a cada vista.",
         "salud": _salud(err_estado is None, ms_estado > 1500),
         "metricas": [f"/estado en {ms_estado} ms", f"hora del dato {str(est.get('hora_dato') or '—')[11:16]}",
                      err_estado or "sin errores"]},
        {"id": "vistas", "nombre": "Vistas por rol", "archivo": "frontend/src/features",
         "que": "Jefatura, COGRID, Científico, Analista, Gestión y Tesista leen el mismo estado.",
         "salud": "ok", "metricas": ["6 vistas", "React + TanStack Query", "MapLibre · ECharts"]},
    ]
    indicadores = [
        {"nombre": "Entrega en el aire (PDR)", "valor": f"{pdr_aire} %" if pdr_aire is not None else "—",
         "meta": "≥ 95 %", "salud": etapas[2]["salud"]},
        {"nombre": "Tramas rechazadas por MAC o seq", "valor": str(g.get("rechazados", 0)), "meta": "0",
         "salud": "aviso" if g.get("rechazados") else ("ok" if activa else "inactivo")},
        {"nombre": "Cola hacia la central", "valor": str(enl.get("pendientes", 0)), "meta": "≤ 20",
         "salud": etapas[4]["salud"]},
        {"nombre": "Edad del último dato en Bronce", "valor": _edad_txt(_edad(_iso((capas.get("bronce") or {}).get("u")))),
         "meta": "≤ 5 min (×1)", "salud": etapas[5]["salud"]},
        {"nombre": "Ciclo de la central (Plata + Oro + modelo)",
         "valor": f"{round(sum(v for v in ts.values() if isinstance(v, (int, float))), 2)} s" if ts else "—",
         "meta": "< 10 s", "salud": "ok" if ts and sum(v for v in ts.values() if isinstance(v, (int, float))) < 10
         else ("aviso" if ts else "inactivo")},
        {"nombre": "Cálculo de /estado", "valor": f"{ms_estado} ms", "meta": "< 1,5 s", "salud": etapas[9]["salud"]},
    ]
    return {"activa": activa, "hora": datetime.now(timezone.utc).isoformat(), "etapas": etapas,
            "indicadores": indicadores, "recorrido": _recorrido(),
            "central_error": cen.get("error")}
