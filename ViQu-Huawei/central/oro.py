"""Vistas Oro para el visualizador ViQu: estado consolidado por estación y por quebrada, ETA, perfil y series.

Todo se calcula en el servidor a partir de Gold (gold_serie_5min, gold_predicciones, gold_alerta) y de la geometría
versionada (geo/). El visualizador solo presenta lo que sale de aquí (central/api_v1.py → central/contrato.py).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache

import pandas as pd

import config as C
from central import geo, protocolo
from comun import almacen
from comun.archivos import leer_json

ORDEN = {"GRIS": 0, "VERDE": 1, "AMARILLO": 2, "ROJO_SC": 3, "ROJO": 4}
TRONCAL = {"4G": "internet", "satélite": "iridium", "sin enlace": "sin_enlace"}


# ------------------------------------------------------------------------------------------------- reloj y modo
def simulacion() -> dict:
    """Estado de la corrida en vivo (simulacion/control.py), sin lanzar procesos."""
    t = leer_json(C.DIR_VIVO / "terreno.json") if (C.DIR_VIVO / "terreno.json").exists() else {}
    corriendo = bool(t) and not t.get("detenido") and not t.get("terminado")
    return {"corriendo": corriendo, "modo": t.get("modo"), "escenario": t.get("situacion_nombre"),
            "factor": t.get("factor"), "progreso": t.get("progreso"), "pausa": bool(t.get("pausa")),
            "_t_virtual": t.get("t_virtual"), "_central": t.get("central", {})}


def ahora() -> datetime:
    """Reloj de referencia para juzgar la frescura: el de la simulación si hay una corrida, si no el real."""
    s = simulacion()
    if s["corriendo"] and s["_t_virtual"]:
        return datetime.fromtimestamp(float(s["_t_virtual"]), timezone.utc)
    return datetime.now(timezone.utc)


CENTRAL_CADA_S = 10            # la central en vivo consolida cada 10 s reales (simulacion/control.py → --cada 10)


def ciclo() -> int:
    """Ciclo de consolidación en el reloj de los datos. En simulación a ×f, cada ciclo real de la central equivale
    a f × 10 s del escenario: sin escalarlo, todo dato saldría «viejo» a ×60."""
    s = simulacion()
    if s["corriendo"] and s["factor"]:
        return int(max(C.CICLO_S, float(s["factor"]) * CENTRAL_CADA_S * 1.5))
    return C.CICLO_S


def modo() -> str:
    if C.MODO == "terreno" and not simulacion()["corriendo"]:
        return "operativo"                      # equipos reales en terreno (rama ViQu-Huawei, config.MODO)
    return "simulacion" if simulacion()["corriendo"] or C.TRL < 4 else "operativo"


def troncal() -> str:
    s = simulacion()
    if s["corriendo"]:
        return TRONCAL.get(s["_central"].get("camino", "4G"), "internet")
    return "internet"


def hora_dato() -> datetime | None:
    """Último dato consolidado HASTA el reloj de referencia (en simulación, el del escenario: una corrida de una
    catástrofe pasada no debe mezclarse con datos posteriores de otras corridas)."""
    try:
        v = almacen.filas("SELECT max(ts) AS m FROM gold_serie_5min WHERE ts <= ? AND nivel_cm IS NOT NULL", [ahora()])
        return v[0]["m"] if v else None
    except Exception:                                              # noqa: BLE001 — base vacía
        return None


# ------------------------------------------------------------------------------------------------- territorio
@lru_cache(maxsize=1)
def _registro() -> dict:
    try:
        return json.loads((C.GEO / "quebradas.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"quebradas": []}


def _id_quebrada(nombre: str | None) -> str | None:
    return next((q["id"] for q in _registro()["quebradas"] if q["nombre"] == nombre), None)


def _umbrales() -> dict:
    a = C.ALERTA
    return {"amarillo_cm": a["amarillo"]["nivel_cm"], "rojo_cm": a["rojo"]["nivel_cm"],
            "subida_amarilla_cm_15min": a["amarillo"]["subida_15min_cm"],
            "subida_roja_cm_15min": a["rojo"]["subida_15min_cm"]}


def estaciones() -> list[dict]:
    out = []
    for nid, d in sorted(C.NODOS.items()):
        sub = geo.cuenca_de(nid) or {}
        out.append({"id": nid, "codigo": geo.etiqueta(nid), "nombre": d["nombre"], "rol": d["rol"],
                    "quebrada_id": _id_quebrada(d.get("quebrada")), "posicion": d.get("posicion"),
                    "lat": d["lat"], "lon": d["lon"], "cota_m": d.get("cota_m"),
                    "km_desembocadura": d.get("km_desembocadura"), "tc_min": sub.get("tc_min"),
                    "tc_rango_min": sub.get("tc_rango_min"),
                    "area_km2": sub.get("area_km2"), "ilustrativo": bool(d.get("ilustrativo")),
                    "cliente": d.get("cliente", "publico"),
                    "umbrales": _umbrales() if d["rol"] == "sensor" else None})
    g = C.GATEWAY
    out.append({"id": 0, "codigo": "GW", "nombre": g["nombre"], "rol": "gateway", "lat": g["lat"], "lon": g["lon"],
                "cota_m": g.get("cota_m"), "umbrales": None})
    return out


def quebradas() -> list[dict]:
    est = estaciones()
    return [{**q, "estaciones": [e for e in est if e.get("quebrada_id") == q["id"]]} for q in _registro()["quebradas"]]


def quebrada(qid: str) -> dict | None:
    return next((q for q in quebradas() if q["id"] == qid), None)


def ambitos() -> list[dict]:
    """Drill-down región → comuna → quebrada. Solo las quebradas con red en la fase vigente están activas."""
    qs = _registro()["quebradas"]
    out = [{"id": "coquimbo", "nombre": "Región de Coquimbo", "nivel": "region", "padre": None, "activo": False, "fase": 4}]
    comunas = {}
    for q in qs:
        comunas.setdefault(q["comuna"], min(q["fase"], 2))
    for c, f in comunas.items():
        out.append({"id": c.lower().replace(" ", "-"), "nombre": c, "nivel": "comuna", "padre": "coquimbo",
                    "activo": False, "fase": 2})
    for q in qs:
        out.append({"id": q["id"], "nombre": q["nombre"], "nivel": "quebrada", "padre": q["comuna"].lower().replace(" ", "-"),
                    "activo": True, "fase": q["fase"]})
    return out


# ------------------------------------------------------------------------------------------------- estado
def _df(sql: str, p=()) -> pd.DataFrame:
    try:
        return almacen.consultar(sql, p)
    except Exception:                                              # noqa: BLE001
        return pd.DataFrame()


def _num(v, nd: int = 2):
    """Número redondeado o None (acepta None, NaN, NA de pandas y textos no numéricos)."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else round(f, nd)


def _ent(v) -> int | None:
    n = _num(v, 0)
    return None if n is None else int(n)


def _campo(f, col: str):
    """Valor de una columna de la fila, o None si la fila o la columna no existen."""
    if f is None:
        return None
    try:
        return f[col]
    except (KeyError, IndexError, AttributeError):
        return None


def _eta(nid: int, km_est: float | None, qid: str | None) -> list[dict]:
    """ETA de la onda desde la estación a cada punto de impacto aguas abajo (km menor)."""
    q = next((x for x in _registro()["quebradas"] if x["id"] == qid), None)
    if km_est is None or not q:
        return []
    v = C.ONDA["celeridad_m_s"]
    return [{"punto_id": p["id"], "minutos": round((km_est - p["km_desembocadura"]) * 1000 / v / 60, 1),
             "metodo": C.ONDA["etiqueta"]}
            for p in q["puntos_impacto"] if p["km_desembocadura"] < km_est]


def estado(ref: datetime | None = None, prev: pd.DataFrame | None = None, tr: str | None = None,
           iso: float | None = None) -> dict:
    """Estado consolidado al instante `ref` (por omisión, el reloj del servidor). `prev`, `tr` e `iso` permiten
    grabar escenarios pasados con el mismo contrato (herramientas/grabar_contrato.py)."""
    vivo = ref is None
    ref = ref or ahora()
    cic = ciclo() if vivo else C.CICLO_S
    ult = _df("""SELECT DISTINCT ON (node_id) node_id, ts, nivel_cm, subida_15min_cm, lluvia_1h_mm, lluvia_6h_mm,
                        humedad_pct, vib_nivel, bateria_mv, alerta, motivos
                 FROM gold_serie_5min WHERE ts <= ? AND nivel_cm IS NOT NULL ORDER BY node_id, ts DESC""", [ref])
    conf = _df("SELECT DISTINCT ON (node_id) node_id, ts, estado, confirmado, mensaje FROM gold_alerta WHERE ts <= ? "
               "ORDER BY node_id, ts DESC", [ref])
    # última alerta del gateway por nodo; si es posterior a la última trama, es la de pérdida de señal (gateway/vigilar)
    ult_alerta = {int(r.node_id): r for r in conf.itertuples()} if len(conf) else {}
    conf = {int(r.node_id): (r.estado, bool(r.confirmado)) for r in conf.itertuples()} if len(conf) else {}
    if prev is None:
        prev = _df("SELECT node_id, ts, horizonte_min, nivel_pred_cm, banda_inf_cm, banda_sup_cm, alerta_roja "
                   "FROM gold_predicciones")
    radio = _df("""SELECT DISTINCT ON (node_id) node_id, saltos, via_node, rssi_dbm, snr_db, latencia_s
                   FROM silver_lecturas WHERE ts <= ? ORDER BY node_id, ts DESC""", [ref])
    radio = {int(r.node_id): r for r in radio.itertuples()} if len(radio) else {}
    tr = tr or troncal()
    if vivo:
        try:
            from central import fuentes
            iso = fuentes.isoterma().get("cota_m")
        except Exception:                                          # noqa: BLE001
            iso = None

    lecturas, por_q = [], {}
    for e in estaciones():
        if e["rol"] != "sensor":
            continue
        nid = e["id"]
        f = ult[ult["node_id"] == nid].iloc[0] if len(ult) and (ult["node_id"] == nid).any() else None
        ts = f["ts"].to_pydatetime() if f is not None else None
        edad = (ref - ts).total_seconds() if ts is not None else None
        vieja = edad is None or edad > 2 * cic
        sev = str(_campo(f, "alerta") or "GRIS")
        if sev not in ORDEN:
            sev = "GRIS"
        if sev == "ROJO" and conf.get(nid, ("", True))[0] == "ROJO" and not conf[nid][1]:
            sev = "ROJO_SC"
        sin_senal = bool(vieja and f is not None and edad > 6 * cic)
        a = ult_alerta.get(nid)
        if sin_senal and a is not None and ts is not None and a.ts > ts and a.estado == "ROJO":
            sev = "ROJO" if a.confirmado else "ROJO_SC"            # el gateway declaró ROJO por pérdida de señal
        if sin_senal and ORDEN.get(sev, -1) < ORDEN["AMARILLO"]:
            sev = "GRIS"                                           # sin dato reciente: no se afirma un estado
        # Rama ViQu-Huawei (falencia B2): perder la señal NUNCA baja un amarillo o un rojo a gris. Se mantiene el último
        # estado con la marca «sin señal desde…» hasta que vuelva el dato o el operador lo revise (puede ser el
        # sensor arrastrado por el aluvión). Coherente con comun/reglas.con_histeresis en el gateway.
        rd = radio.get(nid)
        p = prev[prev["node_id"] == nid] if len(prev) else prev
        if len(p) and ts is not None:              # solo la previsión hecha con este mismo dato (no la de otra corrida)
            p = p[(pd.to_datetime(p["ts"], utc=True) - pd.Timestamp(ts)).abs() <= pd.Timedelta(seconds=2 * cic)]
            p = p.dropna(subset=["horizonte_min", "nivel_pred_cm"])
        sub = _num(_campo(f, "subida_15min_cm"), 3)
        hum = _num(_campo(f, "humedad_pct"))
        lect = {
            "node_id": nid, "nivel_cm": _num(_campo(f, "nivel_cm"), 1),
            "tasa_cm_min": None if sub is None else round(sub / 15.0, 3),
            "lluvia_1h_mm": _num(_campo(f, "lluvia_1h_mm"), 1),
            "lluvia_6h_mm": _num(_campo(f, "lluvia_6h_mm"), 1),
            "saturacion_pct": None if hum is None else round(min(100.0, 100 * hum / C.SUELO["theta_sat_pct"]), 1),
            "vib_nivel": _ent(_campo(f, "vib_nivel")),
            "bateria_mv": _num(_campo(f, "bateria_mv"), 0),
            "severidad": sev, "senapred": protocolo.SENAPRED[sev], "confirmado": sev != "ROJO_SC",
            "motivos": str(_campo(f, "motivos") or "") if f is not None else "sin datos",
            "prevision": [{"horizonte_min": int(r.horizonte_min), "nivel_pred_cm": round(float(r.nivel_pred_cm), 1),
                           "banda_inf_cm": round(float(_num(r.banda_inf_cm, 3) if _num(r.banda_inf_cm) is not None else r.nivel_pred_cm), 1),
                           "banda_sup_cm": round(float(_num(r.banda_sup_cm, 3) if _num(r.banda_sup_cm) is not None else r.nivel_pred_cm), 1),
                           "alerta_roja": bool(r.alerta_roja) if r.alerta_roja is not None and not pd.isna(r.alerta_roja) else False}
                          for r in p.sort_values("horizonte_min").itertuples()]
            if len(p) else [],
            "eta": _eta(nid, e.get("km_desembocadura"), e.get("quebrada_id")),
            "frescura": {"ts": ts, "edad_s": None if edad is None else round(edad, 0), "vieja": vieja,
                         "sin_senal": sin_senal},
            "transporte": {"campo": "lora_rns", "troncal": tr,
                           "saltos": _ent(rd.saltos) if rd is not None else None,
                           "via": _ent(rd.via_node) if rd is not None else None,
                           "rssi_dbm": _num(rd.rssi_dbm, 1) if rd is not None else None,
                           "snr_db": _num(rd.snr_db, 1) if rd is not None else None,
                           "latencia_s": _num(rd.latencia_s, 2) if rd is not None else None},
        }
        lecturas.append(lect)
        if e.get("quebrada_id"):
            por_q.setdefault(e["quebrada_id"], []).append(lect)

    qs = []
    for qid, ls in por_q.items():
        con_dato = [l["severidad"] for l in ls if l["severidad"] != "GRIS"] or ["GRIS"]
        peor = max(con_dato, key=ORDEN.get)
        tasas = [l["tasa_cm_min"] for l in ls if l["tasa_cm_min"] is not None]
        etas = [x for l in ls if l["severidad"] in ("AMARILLO", "ROJO", "ROJO_SC") for x in l["eta"]]
        qs.append({"quebrada_id": qid, "severidad": peor, "senapred": protocolo.SENAPRED[peor],
                   "tasa_max_cm_min": max(tasas) if tasas else None,
                   "eta_min_impacto": min(etas, key=lambda x: x["minutos"]) if etas else None,
                   "accion": protocolo.ACCION[peor]})
    todas = [q["severidad"] for q in qs if q["severidad"] != "GRIS"] or ["GRIS"]
    hd = max((l["frescura"]["ts"] for l in lecturas if l["frescura"]["ts"] is not None), default=None)
    return {"hora_servidor": datetime.now(timezone.utc) if vivo else ref, "hora_dato": hd,
            "peor": max(todas, key=ORDEN.get),
            "troncal": tr, "isoterma_m": iso, "quebradas": qs, "estaciones": lecturas,
            "origen_datos": C.MODO, "fuente_umbrales": C.FUENTE_UMBRALES}


# ------------------------------------------------------------------------------------------------- perfil y series
def perfil(qid: str) -> dict | None:
    q = quebrada(qid)
    s = geo.sitio()
    if not q or s.get("quebrada", {}).get("nombre") != q["nombre"]:
        return None
    cauce = s["quebrada"]["cauce"]
    paso = max(1, len(cauce) // 160)
    muestras = [{"km": p["km"], "cota_m": p["elev_m"]} for p in cauce[::paso]]
    if muestras[-1]["km"] != cauce[-1]["km"]:
        muestras.append({"km": cauce[-1]["km"], "cota_m": cauce[-1]["elev_m"]})
    # frente estimado: la estación más aguas abajo en rojo/amarillo, desplazada por el tiempo desde el cambio de alerta
    frente = None
    est = {l["node_id"]: l for l in estado()["estaciones"]}
    activas = [e for e in q["estaciones"] if est.get(e["id"], {}).get("severidad") in ("ROJO", "ROJO_SC", "AMARILLO")
               and e.get("km_desembocadura") is not None]
    if activas:
        e = min(activas, key=lambda x: x["km_desembocadura"])
        cambio = _df("SELECT max(ts) AS ts FROM gold_alerta WHERE node_id = ? AND estado IN ('AMARILLO','ROJO')", [e["id"]])
        if len(cambio) and cambio["ts"].iloc[0] == cambio["ts"].iloc[0]:
            dt = (ahora() - cambio["ts"].iloc[0].to_pydatetime()).total_seconds()
            frente = max(0.0, round(e["km_desembocadura"] - dt * C.ONDA["celeridad_m_s"] / 1000, 2))
        else:
            frente = e["km_desembocadura"]
    return {"quebrada_id": qid, "muestras": muestras, "estaciones": q["estaciones"], "puntos_impacto": q["puntos_impacto"],
            "celeridad_m_s": C.ONDA["celeridad_m_s"], "frente_km": frente,
            "metodo": "Cota del cauce desde Copernicus GLO-30 sobre el trazado OSM (geo/sitio.json). Frente: "
                      + C.ONDA["metodo"]}


SERIES = {"nivel_cm": ("nivel_cm", "cm"), "nivel_crudo_cm": ("nivel_crudo_cm", "cm"),
          "tasa_cm_min": ("subida_15min_cm / 15.0", "cm/min"), "lluvia_mm": ("lluvia_mm", "mm/5 min"),
          "lluvia_1h_mm": ("lluvia_1h_mm", "mm/h"), "saturacion_pct": (f"LEAST(100, 100 * humedad_pct / {C.SUELO['theta_sat_pct']})", "%"),
          "humedad_pct": ("humedad_pct", "%"), "bateria_mv": ("bateria_mv", "mV"), "rssi_dbm": ("rssi_dbm", "dBm"),
          "vib_nivel": ("vib_nivel", "0–2")}


def serie(node_id: int, horas: float = 24, variables: list[str] | None = None, hasta: datetime | None = None) -> dict:
    vs = [v for v in (variables or ["nivel_cm", "tasa_cm_min", "lluvia_mm", "saturacion_pct"]) if v in SERIES]
    fin = hasta or min(ahora(), hora_dato() or ahora())
    ini = pd.Timestamp(fin) - pd.Timedelta(hours=min(float(horas), 24 * 31))
    cols = ", ".join(f'{SERIES[v][0]} AS "{v}"' for v in vs)
    d = _df(f"SELECT ts, {cols} FROM gold_serie_5min WHERE node_id = ? AND ts > ? AND ts <= ? ORDER BY ts",
            [node_id, ini.to_pydatetime(), fin])
    return {"node_id": node_id, "ts": [t.to_pydatetime() for t in d["ts"]] if len(d) else [],
            "variables": {v: [None if x != x else round(float(x), 3) for x in d[v]] if len(d) else [] for v in vs},
            "unidades": {v: SERIES[v][1] for v in vs}}
