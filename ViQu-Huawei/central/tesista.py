"""Vista del rol Tesista: los aspectos informáticos de cada parte del sistema, con datos reales del momento.

  simulacion()     procesos (terreno y central), reloj y velocidad, nodos (seq, batería, RSSI, modo rápido), gateway
                   (tramas recibidas, rechazadas, perdidas en el aire), cola hacia la central y la última trama
                   decodificada byte a byte (24 B con MAC).
  medallon()       filas, tamaño en disco y último instante de cada tabla Bronce / Plata / Oro, tiempos de cada etapa
                   del último ciclo de la central, y el modelo vigente (versión y métricas).
  visualizacion()  servicio (PID, puerto, desde), contrato (endpoints, esquemas OpenAPI), tamaño del último /estado,
                   build del frontend (archivos y pesos), dependencias y política de seguridad.

Solo lectura. Nada de esto altera el sistema.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import config as C
from comun import almacen
from comun.archivos import leer_json

TABLAS = {
    "bronce": [("bronze_trama", "ts", "Tramas de 24 B aceptadas por el gateway, con metadatos de radio")],
    "plata": [("silver_lecturas", "ts", "Lecturas validadas: nivel crudo, Kalman, atípicos, flags"),
              ("silver_estado_nodos", "ts", "Estado de cada nodo: batería, RSSI, SNR, saltos, latencia")],
    "oro": [("gold_serie_5min", "ts", "Serie de 5 min con lluvia acumulada, subida, alerta y motivos"),
            ("gold_predicciones", "ts", "Previsión 15/30/60/120 min con banda y explicación SHAP"),
            ("gold_alerta", "ts", "Registro de alertas del operador, cadena HMAC"),
            ("gold_eventos", "ts_inicio", "Eventos de crecida consolidados"),
            ("gold_red", "ts_ultima", "PDR, RSSI, SNR y latencias por nodo")],
}
PROCESO = {
    "simulacion": [
        ("Escenario", "simulacion/escenario.py · hidrologia.py",
         "Lluvia (sintética, CEAZA en vivo o catástrofe documentada) → humedad del suelo y nivel del cauce."),
        ("Nodos (firmware)", "simulacion/lote.py · HalSim",
         "Misma lógica del firmware ESP32: medición, modo rápido, seq persistente, trama de 24 B con HMAC truncado."),
        ("Aire LoRa / Reticulum", "simulacion/medio_lora.py · red.py",
         "Pérdidas por terreno (GLO-30), colisiones y saltos por el repetidor hasta el gateway."),
        ("Gateway", "gateway/ingesta.py · capa_critica.py · reenvio.py · enlace.py",
         "Verifica MAC y seq, capa crítica (rojo confirmado o no), cola persistente y envío por 4G o Iridium."),
    ],
    "medallon": [
        ("Bronce", "central/carga.py", "Ingesta inmutable e idempotente (clave node_id+seq y node_id+ts)."),
        ("Plata", "central/silver.py · comun/kalman.py", "Rangos físicos, deduplicación, filtro de Kalman y atípicos."),
        ("Oro", "central/gold.py · modelo.py · oro.py",
         "Agregación de 5 min, reglas con histéresis, modelo XGBoost por horizonte, cm/min, saturación y ETA."),
    ],
    "visualizacion": [
        ("Contrato", "central/contrato.py → /openapi.json → frontend/src/types/api.gen.ts",
         "Modelos Pydantic como fuente única; los tipos TypeScript se generan, no se escriben a mano."),
        ("Servidor", "central/api.py · api_v1.py · api_datos.py · seguridad.py",
         "FastAPI: REST + SSE, API pública con claves, control de acceso local/remoto y registro firmado."),
        ("Cliente", "frontend/src (React 19, TanStack Query, Zustand, MapLibre, ECharts)",
         "Una fuente de datos (servidor o demo), estado por SSE con respaldo de consulta, mapa con feature-state."),
    ],
}


def _filas(sql: str, p=()):
    try:
        return almacen.filas(sql, p)
    except Exception:                                              # noqa: BLE001
        return []


def simulacion() -> dict:
    from simulacion import control
    e = control.estado()
    t, c = e.get("terreno", {}), e.get("central", {})
    nodos = []
    for nid, n in (t.get("nodos") or {}).items():
        u = n.get("ultimo") or {}
        nodos.append({"id": int(nid), "nombre": n.get("nombre"), "rol": n.get("rol"), "seq": n.get("seq"),
                      "soc": n.get("soc"), "modo_rapido": n.get("modo_rapido"), "apagado": n.get("apagado"),
                      "rssi_dbm": u.get("rssi_dbm"), "entregado": u.get("entregado"), "bateria_mv": u.get("bateria_mv"),
                      "real": n.get("real")})
    trama = None
    ult = _filas("SELECT node_id, seq, payload_hex, rx FROM bronze_trama ORDER BY rx DESC LIMIT 1")
    if ult:
        from comun import telemetria as T
        try:
            clave = T.derivar_clave_nodo(bytes.fromhex(C.CLAVE_MAESTRA_HEX), int(ult[0]["node_id"]))
            d = T.desglose(bytes.fromhex(ult[0]["payload_hex"]), clave)
            trama = {"node_id": ult[0]["node_id"], "seq": ult[0]["seq"], "rx": ult[0]["rx"], "hex": ult[0]["payload_hex"],
                     **d}
        except Exception as ex:                                    # noqa: BLE001
            trama = {"error": str(ex)[:200]}
    return {"activa": e["activa"], "sana": e["sana"], "caidos": list(e["caidos"]),
            "modo": t.get("modo"), "escenario": t.get("situacion_nombre"), "factor": t.get("factor"),
            "pausa": bool(t.get("pausa")), "progreso": t.get("progreso"),
            "t_virtual": datetime.fromtimestamp(t["t_virtual"], timezone.utc) if t.get("t_virtual") else None,
            "inicio": t.get("inicio"), "fin": t.get("fin"), "terreno_texto": t.get("terreno_texto"),
            "aluviones": t.get("aluviones"), "procesos": {k: {"pid": v.get("pid"), "args": " ".join(v.get("args", [])[:4])}
                                                         for k, v in (e.get("procesos") or {}).items()},
            "nodos": nodos, "gateway": t.get("gateway"), "central_enlace": t.get("central"),
            "central": {k: c.get(k) for k in ("ciclo", "tiempos_s", "silver", "gold", "prediccion", "bronze_vivo", "error")},
            "trama": trama, "proceso": PROCESO["simulacion"]}


def medallon() -> dict:
    capas = {}
    for capa, tablas in TABLAS.items():
        filas = []
        for tabla, col, desc in tablas:
            r = _filas(f'SELECT count(*) AS n, max("{col}") AS ultimo, pg_total_relation_size(?) AS bytes FROM {tabla}',
                       [tabla])
            filas.append({"tabla": tabla, "descripcion": desc, "filas": r[0]["n"] if r else None,
                          "ultimo": r[0]["ultimo"] if r else None,
                          "mb": round((r[0]["bytes"] or 0) / 1e6, 1) if r else None})
        capas[capa] = filas
    central = leer_json(C.DIR_VIVO / "central.json") if (C.DIR_VIVO / "central.json").exists() else {}
    try:
        m = json.loads((C.MODELOS / "metricas.json").read_text(encoding="utf-8"))
        vig = leer_json(C.MODELOS / "vigente.json") if (C.MODELOS / "vigente.json").exists() else {}
    except (OSError, ValueError):
        m, vig = {}, {}
    hz = {}
    for k, v in (m.get("metricas") or {}).items():          # metricas.json: {"15min": {...}, ...}
        roja = ((v.get("alerta_rojo") or {}).get("modelo") or {})
        hz[k.replace("min", "")] = {"precision": roja.get("precision"), "deteccion": roja.get("deteccion_POD"),
                                    "pr_auc": roja.get("pr_auc"), "nse": (v.get("modelo_eventos") or {}).get("NSE"),
                                    "umbral_cm": v.get("umbral_alerta")}
    modelo = {"version": vig.get("version") or vig.get("id"), "experimental": m.get("experimental", True),
              "entrenado": m.get("entrenado"), "horizontes": hz}
    return {"capas": capas, "ciclo": {k: central.get(k) for k in ("ciclo", "tiempos_s", "silver", "gold", "prediccion",
                                                                   "error", "ultimo")},
            "base": almacen.estado_motor(), "modelo": modelo, "proceso": PROCESO["medallon"]}


def visualizacion(app) -> dict:
    from fastapi.encoders import jsonable_encoder

    from central import oro
    from central.contrato import Estado
    from lanzador import servicio
    t0 = time.perf_counter()
    est = oro.estado()
    ms = round((time.perf_counter() - t0) * 1000)
    peso = len(json.dumps(jsonable_encoder(Estado(**est))))
    esquema = app.openapi()
    rutas = sorted(x for x in esquema.get("paths", {}) if x.startswith("/api/")) +         [f"/api/datos{x}" for x in __import__("central.api_datos", fromlist=["app"]).app.openapi().get("paths", {})]
    dist = C.FRONTEND_DIST / "assets"
    archivos = sorted(((p.name, p.stat().st_size) for p in dist.glob("*")), key=lambda x: -x[1]) if dist.exists() else []
    try:
        pkg = json.loads((C.FRONTEND_DIST.parent / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pkg = {}
    s = servicio.estado()
    return {"servicio": s, "estado_ms": ms, "estado_bytes": peso, "ciclo_s": oro.ciclo(),
            "endpoints": len(rutas), "esquemas": len(esquema.get("components", {}).get("schemas", {})),
            "rutas": rutas[:80],
            "build": {"archivos": len(archivos), "kb_total": round(sum(b for _, b in archivos) / 1024),
                      "mayores": [{"archivo": n, "kb": round(b / 1024)} for n, b in archivos[:6]]},
            "dependencias": pkg.get("dependencies", {}),
            "seguridad": {"escucha": "127.0.0.1 (sin puertos hacia la red)",
                          "remoto": "solo por túnel con Cloudflare Access + usuario de ViQu",
                          "api_publica": "/api/datos/v1 con clave y límite por minuto",
                          "registro": "datos/accesos.jsonl encadenado con HMAC"},
            "proceso": PROCESO["visualizacion"]}
