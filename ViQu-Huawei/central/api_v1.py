"""API del visualizador ViQu: /api/v1 (contrato en central/contrato.py, cálculo en central/oro.py).

Solo lectura del Medallón, salvo la sesión y el registro del acta del COGRID. El flujo en vivo va por SSE
(/api/v1/stream): un evento `estado` en cada cambio de la hora del dato (y un latido cada 15 s).
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse

import config as C
from central import contrato as K
from central import fuentes, oro, protocolo
from comun import almacen, usuarios

r = APIRouter(prefix="/api/v1", tags=["visualizador"])


# ------------------------------------------------------------------------------------------------- sesión
def _clave() -> bytes:
    return hmac.new(bytes.fromhex(C.CLAVE_MAESTRA_HEX), b"viqu-sesion", hashlib.sha256).digest()


def _firmar(datos: dict) -> str:
    cuerpo = base64.urlsafe_b64encode(json.dumps(datos, separators=(",", ":")).encode()).decode().rstrip("=")
    firma = hmac.new(_clave(), cuerpo.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{cuerpo}.{firma}"


REVOCADOS = C.DATOS / "tokens_revocados.json"


def _revocados() -> set[str]:
    try:
        return set(json.loads(REVOCADOS.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def _leer_token(token: str) -> dict | None:
    try:
        cuerpo, firma = token.split(".")
        if not hmac.compare_digest(hmac.new(_clave(), cuerpo.encode(), hashlib.sha256).hexdigest()[:32], firma):
            return None
        d = json.loads(base64.urlsafe_b64decode(cuerpo + "=" * (-len(cuerpo) % 4)))
        if d.get("exp", 0) <= time.time() or d.get("jti") in _revocados():
            return None
        return d
    except (ValueError, json.JSONDecodeError):
        return None


def sesion_actual(authorization: str | None = Header(None)) -> dict | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    return _leer_token(authorization[7:])


# Roles que ven todo en modo lectura (el tesista revisa el sistema completo). No registran acta ni guardan escenarios.
LECTURA_TOTAL = ("tesista",)


def exige(*roles: str):
    def dep(s: dict | None = Depends(sesion_actual)) -> dict:
        if s is None:
            raise HTTPException(401, "Inicia sesión")
        if roles and s["rol"] not in roles:
            raise HTTPException(403, f"Esta vista es para: {', '.join(roles)}")
        return s
    return dep


@r.post("/sesion", response_model=K.Sesion)
def sesion(sol: K.SolicitudSesion, req: Request = None):  # type: ignore[assignment]
    """Siempre usuario y clave (comun/usuarios.py): el servidor decide el rol. Sin usuarios creados responde 409
    (se crean en el iniciador → Usuarios). Solo con config.SESION_LIBRE (pruebas) y sin usuarios se acepta elegir el
    rol sin clave, y únicamente desde este equipo. 5 intentos fallidos bloquean 15 min."""
    from central import seguridad
    local = seguridad.es_local(req) if req is not None else True
    ip = seguridad.ip_real(req) if req is not None else "local"
    claves_bloqueo = (f"ip:{ip}", f"usuario:{(sol.usuario or '').lower()}")
    if seguridad.BLOQUEO.bloqueado(*claves_bloqueo):
        raise HTTPException(429, "Demasiados intentos fallidos: espera 15 minutos")
    sin_usuarios = not usuarios.usuarios()
    prototipo = sin_usuarios and bool(getattr(C, "SESION_LIBRE", False))
    if sin_usuarios and not prototipo:
        raise HTTPException(409, "Sin usuarios: créalos en el iniciador (Usuarios) o con "
                                 "python -m comun.usuarios crear-todos")
    if prototipo and not local:
        raise HTTPException(403, "El acceso desde fuera del equipo exige usuarios: créalos con "
                                 "python -m comun.usuarios crear")
    if prototipo:
        if not sol.rol:
            raise HTTPException(400, "Elige un rol")
        nombre, rol = (sol.nombre or "").strip()[:60] or "Invitado", sol.rol
    else:
        u = usuarios.autenticar(sol.usuario or "", sol.clave or "")
        if not u:
            seguridad.BLOQUEO.fallo(*claves_bloqueo)
            if req is not None:
                seguridad.anotar(req, 401, sol.usuario, "ingreso fallido")
            raise HTTPException(401, "Usuario o clave incorrectos")
        seguridad.BLOQUEO.exito(*claves_bloqueo)
        rol = usuarios.ROL_VIQU.get(u["rol"], u["rol"])
        if rol not in usuarios.ROLES_VIQU:
            raise HTTPException(403, "Ese usuario no tiene un rol del visualizador")
        nombre = u.get("nombre_completo") or u.get("nombre") or sol.usuario
    import secrets
    tok = _firmar({"nombre": nombre, "rol": rol, "exp": time.time() + 12 * 3600, "jti": secrets.token_hex(8)})
    if req is not None:
        seguridad.anotar(req, 200, f"{nombre} ({rol})", "ingreso")
    return {"token": tok, "nombre": nombre, "rol": rol, "prototipo": prototipo}


@r.post("/sesion/salir")
def salir(authorization: str | None = Header(None)):
    """Revoca el token (cerrar sesión): deja de servir aunque no haya vencido."""
    d = _leer_token(authorization[7:]) if authorization and authorization.startswith("Bearer ") else None
    if d and d.get("jti"):
        from comun.archivos import escribir_json_atomico
        escribir_json_atomico(REVOCADOS, sorted(_revocados() | {d["jti"]}))
    return {"ok": True}


@r.get("/accesos")
def accesos(limite: int = 300, s: dict = Depends(exige("analista", *LECTURA_TOTAL))):
    """Registro de accesos encadenado con HMAC (central/seguridad.py)."""
    from central import seguridad
    return seguridad.leer_accesos(min(int(limite), 2000))


# ------------------------------------------------------------------------------------------------- contexto y territorio
@r.get("/contexto", response_model=K.Contexto)
def contexto():
    from central import geo
    s = oro.simulacion()
    res = geo.resumen_fase(C.FASE_RED)
    texto = (f"{C.FASES[C.FASE_RED]['nombre']}: {res.get('quebradas', 0)} quebrada(s), {res.get('sensores', 0)} "
             f"sensores, {res.get('repetidores', 0)} repetidores, {res.get('gateways', 0)} gateway") if res else C.FASE_RED
    return {"modo": oro.modo(), "despliegue": C.DESPLIEGUE, "trl": C.TRL, "fase_red": C.FASE_RED, "fase_texto": texto,
            "hora_servidor": datetime.now(timezone.utc), "hora_dato": oro.hora_dato(), "ciclo_s": oro.ciclo(),
            "ambitos": oro.ambitos(), "encuadre": C.ENCUADRE.get("aviso", "Apoyo a la decisión: no emite órdenes "
                                                                        "de evacuación."),
            "simulacion": {k: v for k, v in s.items() if not k.startswith("_")}}


@r.get("/quebradas", response_model=list[K.Quebrada])
def quebradas():
    return oro.quebradas()


@r.get("/quebradas/{qid}", response_model=K.Quebrada)
def quebrada(qid: str):
    q = oro.quebrada(qid)
    if not q:
        raise HTTPException(404, "Quebrada desconocida")
    return q


@r.get("/quebradas/{qid}/capas")
def capas(qid: str):
    """GeoJSON de las capas del mapa (FeatureCollection por capa). Geometría estática: se pide una vez."""
    from central import capas as CP
    d = CP.capas(qid)
    if d is None:
        raise HTTPException(404, "Quebrada desconocida")
    return d


@r.get("/quebradas/{qid}/perfil", response_model=K.Perfil)
def perfil(qid: str):
    p = oro.perfil(qid)
    if not p:
        raise HTTPException(404, "Sin perfil para esa quebrada")
    return p


# ------------------------------------------------------------------------------------------------- estado y series
@r.get("/estado", response_model=K.Estado)
def estado():
    return oro.estado()


@r.get("/series", response_model=list[K.Serie])
def series(estaciones: str = Query(..., description="node_id separados por coma"), horas: float = 24,
           variables: str = "nivel_cm,tasa_cm_min,lluvia_mm,saturacion_pct"):
    ids = [int(x) for x in estaciones.split(",") if x.strip().isdigit()][:12]
    return [oro.serie(i, horas, variables.split(",")) for i in ids]


@r.get("/stream")
async def stream():
    """SSE: `estado` cuando cambia la hora del dato o la simulación avanza; latido cada 15 s."""
    async def gen():
        ultimo, latido = None, 0.0
        while True:
            try:
                e = await asyncio.to_thread(oro.estado)
                clave = (str(e["hora_dato"]), e["troncal"], e["peor"])
                if clave != ultimo:
                    ultimo = clave
                    yield f"event: estado\ndata: {json.dumps(jsonable_encoder(K.Estado(**e)))}\n\n"
                elif time.time() - latido > 15:
                    latido = time.time()
                    yield ": latido\n\n"
            except Exception as ex:                                # noqa: BLE001 — se informa y se sigue
                yield f"event: fallo\ndata: {json.dumps({'error': str(ex)[:200]})}\n\n"
            await asyncio.sleep(3)
    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ------------------------------------------------------------------------------------------------- operación
@r.get("/alertas", response_model=list[K.AlertaOperativa])
def alertas(limite: int = 100):
    d = oro._df("SELECT ts, node_id, estado, cambio, confirmado, mensaje FROM gold_alerta WHERE ts <= ? "
                "ORDER BY ts DESC LIMIT ?", [oro.ahora(), min(int(limite), 1000)])
    out = []
    for x in d.itertuples():
        sev = x.estado if x.estado in protocolo.SENAPRED else "GRIS"
        if sev == "ROJO" and x.confirmado is False:
            sev = "ROJO_SC"
        out.append({"ts": x.ts, "node_id": int(x.node_id), "estado": x.estado, "severidad": sev,
                    "senapred": protocolo.SENAPRED[sev], "cambio": x.cambio, "confirmado": x.confirmado,
                    "mensaje": x.mensaje})
    return out


@r.get("/protocolo", response_model=K.Protocolo)
def ver_protocolo():
    peor = oro.estado()["peor"]
    return {"severidad": peor, "senapred": protocolo.SENAPRED[peor], "accion": protocolo.ACCION[peor],
            "pasos": protocolo.PASOS[peor], "acta": protocolo.acta()[-50:], "acta_integra": protocolo.verificar_acta()["ok"]}


@r.post("/protocolo/acta", response_model=K.LineaActa)
def registrar_acta(reg: K.RegistroActa, s: dict = Depends(exige("cogrid", "jefatura"))):
    peor = oro.estado()["peor"]
    return protocolo.registrar(reg.accion[:200], peor, s, reg.nota)


@r.get("/eventos", response_model=list[K.Evento])
def eventos(limite: int = 50):
    d = oro._df("SELECT * FROM gold_eventos WHERE ts_inicio <= ? ORDER BY ts_inicio DESC LIMIT ?",
                [oro.ahora(), min(int(limite), 500)])
    return jsonable_encoder(d.to_dict("records"))


# ------------------------------------------------------------------------------------------------- analista
@r.get("/fuentes", response_model=list[K.FuenteExternaAPI])
def ver_fuentes():
    return fuentes.listar()


@r.get("/catalogo")
def catalogo():
    """Catálogo investigado de fuentes chilenas e internacionales (docs/FUENTES_DATOS.md), con su estado en vivo."""
    return fuentes.catalogo()


@r.get("/transporte", response_model=K.Transporte)
def transporte():
    from central import geo
    from gateway import enlace
    red = oro._df("SELECT * FROM gold_red")
    nodos = [{"node_id": int(x.node_id), "nombre": x.nombre, "rol": x.rol, "pdr_pct": oro._num(x.pdr_pct),
              "rssi_medio_dbm": oro._num(x.rssi_medio_dbm, 1), "snr_medio_db": oro._num(x.snr_medio_db, 1),
              "latencia_p50_s": oro._num(x.latencia_p50_s), "latencia_p95_s": oro._num(x.latencia_p95_s),
              "bateria_ultima_mv": oro._num(x.bateria_ultima_mv, 0), "saltos": int(x.saltos),
              "ts_ultima": x.ts_ultima} for x in red.itertuples()] if len(red) else []
    enl = [{"a": e["a"], "b": e["b"], "d_km": e["d_km"], "margen_db": e["margen_db"], "rssi_dbm": e.get("rssi_dbm"),
            "usado": bool(e.get("usado")), "cerrado": bool(e.get("cerrado"))} for e in geo.red().get("enlaces", [])]
    sat = []
    archivo = next((p for p in (C.DIR_VIVO / "satelite_recibido.jsonl", C.DATOS / "satelite_recibido.jsonl") if p.exists()),
                   C.DATOS / "satelite_recibido.jsonl")      # en simulación lo escribe el terreno en datos/vivo
    for m in enlace.recibidos(archivo, 20):
        sat.append({"tipo": m.get("tipo", "resumen"),
                    "ts": datetime.fromtimestamp(m.get("t", m.get("t_real", 0)), timezone.utc),
                    "sensores": len(m.get("sensores", {})), "bytes": m.get("bytes")})
    ref = oro.ahora()
    n24 = oro._df("SELECT count(*) AS n FROM bronze_trama WHERE rx > ? AND rx <= ?",
                  [datetime.fromtimestamp(ref.timestamp() - 86400, timezone.utc), ref])
    s = oro.simulacion()
    return {"troncal": oro.troncal(), "pendientes_cola": s["_central"].get("pendientes"), "nodos": nodos,
            "enlaces": enl, "satelite": sat,
            "tramas_24h": {"internet": int(n24["n"].iloc[0]) if len(n24) else 0, "iridium": len(sat)}}


@r.get("/calidad", response_model=K.Calidad)
def calidad():
    ref = oro.ahora()
    desde = datetime.fromtimestamp(ref.timestamp() - 86400, timezone.utc)
    serie = oro._df("SELECT node_id, ts FROM gold_serie_5min WHERE sin_datos AND ts > ? AND ts <= ? ORDER BY node_id, ts",
                    [desde, ref])
    brechas = []
    for nid, g in serie.groupby("node_id") if len(serie) else []:
        ts = g["ts"].tolist()
        ini = prev = ts[0]
        for t in ts[1:] + [None]:
            if t is None or (t - prev).total_seconds() > 300:
                brechas.append({"node_id": int(nid), "desde": ini, "hasta": prev,
                                "minutos": (prev - ini).total_seconds() / 60 + 5})
                ini = t
            prev = t if t is not None else prev
    fl = oro._df("SELECT flags_txt, count(*) AS n FROM silver_lecturas WHERE ts > ? AND ts <= ? AND flags_txt <> '' "
                 "GROUP BY 1", [desde, ref])
    flags: dict[str, int] = {}
    for x in fl.itertuples():
        for f in str(x.flags_txt).split("|" if "|" in str(x.flags_txt) else ","):
            if f.strip():
                flags[f.strip()] = flags.get(f.strip(), 0) + int(x.n)
    cu = oro._df("SELECT motivo, count(*) AS n FROM gold_cuarentena GROUP BY 1")
    q = oro._df("SELECT sum(CASE WHEN atipico THEN 1 ELSE 0 END) AS a, sum(CASE WHEN lectura_valida THEN 0 ELSE 1 END) AS i "
                "FROM silver_lecturas WHERE ts > ? AND ts <= ?", [desde, ref])
    return {"brechas": brechas[-100:], "flags": flags,
            "cuarentena": {str(x.motivo): int(x.n) for x in cu.itertuples()} if len(cu) else {},
            "atipicos_24h": int(q["a"].iloc[0] or 0) if len(q) else 0,
            "lecturas_invalidas_24h": int(q["i"].iloc[0] or 0) if len(q) else 0}


@r.get("/auditoria", response_model=list[K.FilaAuditoria])
def auditoria(node_id: int | None = None, horas: float = 6, limite: int = 2000,
              s: dict = Depends(exige("analista", "cientifico", *LECTURA_TOTAL))):
    ref = oro.ahora()
    desde = datetime.fromtimestamp(ref.timestamp() - min(float(horas), 168) * 3600, timezone.utc)
    sql = ("SELECT s.node_id, s.seq, s.ts, b.rx, b.gateway, s.nivel_crudo_cm, s.nivel_kf, s.lluvia_mm, s.flags_txt, "
           "s.lectura_valida, s.atipico, s.rssi_dbm, s.snr_db, s.saltos, s.latencia_s FROM silver_lecturas s "
           "LEFT JOIN bronze_trama b ON b.node_id = s.node_id AND b.seq = s.seq WHERE s.ts > ? AND s.ts <= ?")
    p: list = [desde, ref]
    if node_id is not None:
        sql += " AND s.node_id = ?"
        p.append(node_id)
    d = oro._df(sql + " ORDER BY s.ts DESC LIMIT ?", p + [min(int(limite), 10000)])
    return jsonable_encoder(d.astype(object).where(d.notna(), None).to_dict("records"))


@r.get("/trazabilidad", response_model=K.Trazabilidad)
def trazabilidad(node_id: int, seq: int, s: dict = Depends(exige("analista", "cientifico", *LECTURA_TOTAL))):
    b = oro._df("SELECT gateway, node_id, seq, ts, rx, recibido, payload_hex, distancia_cm, lluvia_mm, humedad_pct, "
                "bateria_mv, flags_txt, rssi_dbm, snr_db, saltos, via_node, latencia_s FROM bronze_trama "
                "WHERE node_id = ? AND seq = ?", [node_id, seq])
    if b.empty:
        raise HTTPException(404, "Esa trama no está en Bronce")
    sl = oro._df("SELECT ts, nivel_crudo_cm, lectura_valida, nivel_kf, vel_kf, \"K\", \"P\", atipico, salto, "
                 "innovacion, flags_txt FROM silver_lecturas WHERE node_id = ? AND seq = ?", [node_id, seq])
    ts = b["ts"].iloc[0]
    g = oro._df("SELECT ts, nivel_cm, subida_15min_cm, lluvia_1h_mm, alerta, motivos FROM gold_serie_5min "
                "WHERE node_id = ? AND ts >= ? ORDER BY ts LIMIT 1", [node_id, ts])
    al = oro._df("SELECT ts, estado, cambio, confirmado, mensaje FROM gold_alerta WHERE node_id = ? AND ts <= ? "
                 "ORDER BY ts DESC LIMIT 1", [node_id, ts])

    def val(df):
        if df.empty:
            return {}
        return {k: (v.isoformat() if hasattr(v, "isoformat") else None if v != v else
                    v.item() if hasattr(v, "item") else v) for k, v in df.iloc[0].items()}
    capas_ = [{"capa": "bronce", "tabla": "bronze_trama", "clave": {"node_id": node_id, "seq": seq}, "valores": val(b)}]
    if len(sl):
        capas_.append({"capa": "plata", "tabla": "silver_lecturas", "clave": {"node_id": node_id, "seq": seq},
                       "valores": val(sl)})
    if len(g):
        capas_.append({"capa": "oro", "tabla": "gold_serie_5min", "clave": {"node_id": node_id, "ts": str(g["ts"].iloc[0])},
                       "valores": val(g)})
    if len(al):
        capas_.append({"capa": "oro", "tabla": "gold_alerta", "clave": {"node_id": node_id, "ts": str(al["ts"].iloc[0])},
                       "valores": val(al)})
    bb = b.iloc[0]
    return {"node_id": node_id, "seq": seq, "capas": capas_,
            "transporte": {"campo": "lora_rns", "troncal": "internet" if str(bb["gateway"]) else "sin_enlace",
                           "saltos": int(bb["saltos"]) if bb["saltos"] == bb["saltos"] else None,
                           "via": int(bb["via_node"]) if bb["via_node"] == bb["via_node"] else None,
                           "rssi_dbm": oro._num(bb["rssi_dbm"], 1), "snr_db": oro._num(bb["snr_db"], 1),
                           "latencia_s": oro._num(bb["latencia_s"])}}


@r.get("/salud")
def salud():
    return {**almacen.estado_motor(), "hora_servidor": datetime.now(timezone.utc).isoformat()}


# ------------------------------------------------------------------------------------------------- gestión
# Costos y mantención, beneficio y calculadora (central/gestion.py). Solo Jefatura (y el Tesista, en lectura).
@r.get("/gestion/catalogo")
def gestion_catalogo(s: dict = Depends(exige("jefatura", *LECTURA_TOTAL))):
    from central import gestion
    return gestion.catalogo()


@r.post("/gestion/calcular")
def gestion_calcular(cfg: dict = Body(...), s: dict = Depends(exige("jefatura", *LECTURA_TOTAL))):
    from central import gestion
    return gestion.calcular(cfg)


@r.post("/gestion/beneficio")
def gestion_beneficio(cuerpo: dict = Body(...), s: dict = Depends(exige("jefatura", *LECTURA_TOTAL))):
    from central import gestion
    return gestion.beneficio(cuerpo.get("config"), int(cuerpo.get("franja_m") or 300), cuerpo.get("pesos"))


@r.get("/gestion/escenarios")
def gestion_escenarios(s: dict = Depends(exige("jefatura", *LECTURA_TOTAL))):
    from central import gestion
    return gestion.escenarios()


@r.post("/gestion/escenarios")
def gestion_guardar(cuerpo: dict = Body(...), s: dict = Depends(exige("jefatura"))):
    from central import gestion
    if not cuerpo.get("nombre") or not isinstance(cuerpo.get("config"), dict):
        raise HTTPException(400, "Falta el nombre o la configuración")
    return gestion.guardar(str(cuerpo["nombre"]), cuerpo["config"])


# ------------------------------------------------------------------------------------------------- tesista
# Aspectos informáticos de la simulación, el Medallón y la visualización (central/tesista.py).
@r.get("/tesista/{parte}")
def tesista(parte: str, req: Request, s: dict = Depends(exige("tesista", "analista"))):
    from central import tesista as T
    if parte == "simulacion":
        return T.simulacion()
    if parte == "medallon":
        return T.medallon()
    if parte == "visualizacion":
        return T.visualizacion(req.app)
    raise HTTPException(404, "Parte desconocida: simulacion, medallon o visualizacion")


# ------------------------------------------------------------------------------------------------- pantalla del gateway
# Lo que decide y pronostica el borde (gateway/estado_borde.py): semáforo de la capa crítica, pronóstico del modelo de
# borde con su explicación y perfil del sitio (quebrada o maqueta). Sin `exige`: en el mismo equipo (la pantalla de 7"
# del kit) se ve sin iniciar sesión; desde otro equipo el middleware exige sesión (central/seguridad.py).
@r.get("/borde")
def borde():
    from gateway import estado_borde
    d = estado_borde.leer()
    if d is None:
        return {"disponible": False,
                "aviso": "El gateway aún no publica su pantalla: arranca el gateway, la simulación en vivo o la maqueta "
                         "virtual (VIQU_PERFIL=maqueta python -m simulacion.maqueta vivo)."}
    from comun.perfiles import limpiar
    return jsonable_encoder(limpiar({"disponible": True, **d}))


@r.get("/borde/perfiles")
def borde_perfiles():
    """Perfiles de sitio del modelo de borde (quebrada, maquetas, otras regiones) con su calibración y validación."""
    from comun import perfiles as PF
    return jsonable_encoder({"activo": PF.obtener().id, "perfiles": PF.resumen()})


# ------------------------------------------------------------------------------------------------- monitoreo y análisis
# Red y equipos (central/red_equipos.py), como la capa 1 de prototipo_crea. Solo lectura.
# La simulación en vivo la ven Analista y Tesista; topología, trama, conexiones y camino del dato, solo el Tesista.
@r.get("/monitoreo/borde")
def monitoreo_borde(s: dict = Depends(exige("cientifico", *LECTURA_TOTAL))):
    """Modelo de borde (rama ViQu-Huawei): motor, métricas, formatos y latencia de inferencia y explicación."""
    from central import modelo_borde
    from comun.perfiles import limpiar
    return jsonable_encoder(limpiar(modelo_borde.estado()))


@r.get("/monitoreo/vivo")
def monitoreo_vivo(s: dict = Depends(exige("analista", *LECTURA_TOTAL))):
    from central import red_equipos
    return jsonable_encoder(red_equipos.vivo())


@r.get("/monitoreo/topologia")
def monitoreo_topologia(s: dict = Depends(exige(*LECTURA_TOTAL))):
    from central import red_equipos
    return jsonable_encoder(red_equipos.topologia())


@r.get("/monitoreo/tramas")
def monitoreo_tramas(limite: int = 120, s: dict = Depends(exige(*LECTURA_TOTAL))):
    from central import red_equipos
    return jsonable_encoder(red_equipos.tramas(limite))


@r.get("/monitoreo/decodificar")
def monitoreo_decodificar(hex: str = Query(..., max_length=200), s: dict = Depends(exige(*LECTURA_TOTAL))):
    from central import red_equipos
    try:
        return red_equipos.decodificar(hex)
    except ValueError as ex:
        raise HTTPException(400, f"No es una trama válida: {ex}") from ex


@r.get("/monitoreo/documento/{nombre}")
def monitoreo_documento(nombre: str, s: dict = Depends(exige(*LECTURA_TOTAL))):
    from central import red_equipos
    if nombre not in ("trama", "hardware"):
        raise HTTPException(404, "Documento desconocido: trama o hardware")
    return red_equipos.documento(nombre)


@r.get("/monitoreo/camino")
def monitoreo_camino(s: dict = Depends(exige(*LECTURA_TOTAL))):
    from central import red_equipos
    return jsonable_encoder(red_equipos.camino())


# ------------------------------------------------------------------------------------------------- control de la simulación
# Solo desde este equipo (central/seguridad.py bloquea /api/v1/sistema a lo remoto). Cambia la velocidad o pausa la
# corrida en vivo escribiendo control.json, que el terreno relee en cada paso.
VELOCIDADES = (0.5, 1, 2, 5, 10, 30, 60, 120, 300, 600)


@r.get("/sistema/simulacion")
def sistema_simulacion():
    s = oro.simulacion()
    return {**{k: v for k, v in s.items() if not k.startswith("_")}, "velocidades": list(VELOCIDADES)}


@r.post("/sistema/simulacion")
def sistema_control(cuerpo: dict = Body(...)):
    from simulacion import control
    s = oro.simulacion()
    if not s["corriendo"]:
        raise HTTPException(409, "No hay una simulación en marcha (iníciala desde el iniciador)")
    if s.get("modo") == "real":
        raise HTTPException(409, "El modo 1:1 con la realidad corre siempre a ×1")
    accion = cuerpo.get("accion")
    if accion == "velocidad":
        f = float(cuerpo.get("factor") or 0)
        if f not in VELOCIDADES:
            raise HTTPException(400, f"Velocidades permitidas: {', '.join(str(v) for v in VELOCIDADES)}")
        control.cambiar(factor=f)
    elif accion in ("pausa", "seguir"):
        control.cambiar(pausa=accion == "pausa")
    else:
        raise HTTPException(400, "accion: velocidad | pausa | seguir")
    return {"ok": True, **control.control()}
