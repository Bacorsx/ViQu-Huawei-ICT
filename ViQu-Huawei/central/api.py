"""API REST de la central (FastAPI, OE2): consulta de Gold y recepción de los gateways. Todo sobre PostgreSQL.

  uvicorn central.api:app --port 8000      (documentación interactiva en /docs)

La recepción de los gateways (POST /central/bronze, desde gateway/reenvio.py) va con mTLS 1.3:
  uvicorn central.api:app --host 0.0.0.0 --port 8443 --ssl-certfile central.crt --ssl-keyfile central.key \\
          --ssl-ca-certs ca_proyecto.crt --ssl-cert-reqs 2        # 2 = CERT_REQUIRED: sin certificado de gateway, no entra
"""
from __future__ import annotations

import json
import time
from datetime import datetime

from fastapi import Body, FastAPI, HTTPException, Query

import config as C
from comun import almacen

app = FastAPI(title="ViQu · API del servidor Medallón", version="1.0.0",
              description="Contrato del visualizador (/api/v1), consulta de Gold y recepción de los gateways.")

from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from central import seguridad  # noqa: E402
from central.api_datos import app as _datos  # noqa: E402
from central.api_v1 import r as _v1   # noqa: E402

app.include_router(_v1)
app.mount("/api/datos", _datos)          # API pública de datos (solo lectura, con clave), al estilo de CEAZA-Met
app.middleware("http")(seguridad.middleware)
if seguridad.origenes_cors():            # solo los orígenes autorizados en credenciales.json → publicacion.origenes
    app.add_middleware(CORSMiddleware, allow_origins=seguridad.origenes_cors(), allow_methods=["GET"],
                       allow_headers=["X-API-Key", "Authorization"])


def _registros(df):
    return json.loads(df.to_json(orient="records", date_format="iso"))


@app.get("/salud")
def salud():
    from comun import cache
    return {**almacen.estado_motor(), "tablas": almacen.tablas(), "cache": cache.estado(),
            "sitio": C.SITIO.get("id"), "hora_servidor": datetime.now().isoformat()}


@app.get("/nodos")
def nodos():
    return [{"node_id": k, **v} for k, v in C.NODOS.items()] + [{"node_id": 0, **C.GATEWAY, "rol": "gateway"}]


@app.get("/red")
def red():
    return _registros(almacen.consultar("SELECT * FROM gold_red"))


@app.get("/serie")
def serie(node_id: int, desde: datetime | None = None, hasta: datetime | None = None,
          columnas: str = Query("nivel_cm,nivel_crudo_cm,lluvia_mm,lluvia_1h_mm,humedad_pct,alerta,kalman_K,kalman_P")):
    cols = [c for c in columnas.split(",") if c.replace("_", "").isalnum()]
    sql = f"SELECT ts, {', '.join(chr(34) + c + chr(34) for c in cols)} FROM gold_serie_5min WHERE node_id = ?"
    p: list = [node_id]
    if desde:
        sql += " AND ts >= ?"; p.append(desde)
    if hasta:
        sql += " AND ts <= ?"; p.append(hasta)
    return _registros(almacen.consultar(sql + " ORDER BY ts", p))


@app.get("/alertas/estado")
def estado_alertas():
    df = almacen.consultar("""SELECT DISTINCT ON (node_id) ts, node_id, nivel_cm, subida_15min_cm, lluvia_1h_mm, alerta, motivos
                              FROM gold_serie_5min ORDER BY node_id, ts DESC""")
    return _registros(df)


@app.get("/alertas/registro")
def registro_alertas(limite: int = 200):
    """Registro del operador (cadena HMAC verificada al cargarlo)."""
    return _registros(almacen.consultar("SELECT ts, node_id, estado, cambio, confirmado, mensaje FROM gold_alerta "
                                        "ORDER BY ts DESC LIMIT ?", [int(limite)]))


@app.get("/alertas/eventos")
def eventos():
    return _registros(almacen.consultar("SELECT * FROM gold_eventos ORDER BY ts_inicio"))


@app.get("/predicciones")
def predicciones(node_id: int | None = None, ts: datetime | None = None):
    """Sin `ts`: última predicción guardada. Con `ts`: recalcula para ese instante (reproducción)."""
    if ts is not None:
        if node_id is None:
            raise HTTPException(400, "node_id es obligatorio cuando se indica ts")
        from central.modelo import predecir_en
        return predecir_en(node_id, ts)
    df = almacen.consultar("SELECT * FROM gold_predicciones")
    if node_id is not None:
        df = df[df["node_id"] == node_id]
    df["shap"] = df.pop("shap_json").map(json.loads)
    return _registros(df)


@app.get("/modelo/metricas")
def metricas():
    return json.loads((C.MODELOS / "metricas.json").read_text(encoding="utf-8"))


@app.get("/modelo/shap_global")
def shap_global():
    return _registros(almacen.consultar("SELECT * FROM gold_shap_global"))


# ---------------------------------------------------------------------------
# Recepción de los gateways (almacenar y reenviar, gateway/reenvio.py): directo a bronze_trama
# ---------------------------------------------------------------------------
@app.post("/central/bronze")
def recibir_lote(cuerpo: dict = Body(...)):
    """Lote de registros de un gateway → bronze_trama. Idempotente: un lote repetido no duplica nada (clave
    (node_id, seq) y (node_id, ts)). Devuelve cuántos registros recibió y cuántos eran nuevos."""
    from central.carga import MINIMOS, cargar_registros
    gateway = str(cuerpo.get("gateway", ""))[:32]
    regs = cuerpo.get("registros") or []
    if not gateway.isalnum() or not isinstance(regs, list):
        raise HTTPException(400, "lote mal formado")
    validos = [r for r in regs if isinstance(r, dict) and MINIMOS <= r.keys()]
    nuevos = cargar_registros(validos, gateway)
    return {"aceptados": len(validos), "nuevos": nuevos, "rechazados": len(regs) - len(validos),
            "isoterma": _isoterma_borde()}


@app.post("/central/borde")
def recibir_borde(cuerpo: dict = Body(...)):
    """Pantalla del gateway (gateway/estado_borde.py) cuando la central está en otro equipo: se guarda la última y la
    sirve GET /api/v1/borde. Mismo control que /central/bronze (solo local o mTLS, central/seguridad.py)."""
    from gateway import estado_borde
    gateway = str(cuerpo.get("gateway", ""))[:32]
    est = cuerpo.get("estado")
    if not gateway.isalnum() or not isinstance(est, dict) or not isinstance(est.get("sensores"), list):
        raise HTTPException(400, "estado mal formado")
    estado_borde.publicar({**est, "gateway": gateway, "t": time.time()})
    return {"ok": True, "isoterma": _isoterma_borde()}


def _isoterma_borde():
    """Bajada al gateway: isoterma 0 °C pronosticada para el umbral regional (config.ISOTERMA_OPERACION)."""
    from central import fuentes
    return fuentes.isoterma_para_borde()


# ---------------------------------------------------------------------------
# Archivos estáticos: sombreado del relieve y el visualizador (frontend/dist), con vuelta a index.html para las
# rutas del cliente (/jefatura, /cogrid, …). Va al final para no tapar la API.
# ---------------------------------------------------------------------------
from fastapi.responses import FileResponse  # noqa: E402


@app.get("/api/v1/geo/sombra.png", include_in_schema=False)
def sombra():
    return FileResponse(C.GEO / "sombra.png", media_type="image/png",
                        headers={"Cache-Control": "public, max-age=86400"})


@app.get("/{ruta:path}", include_in_schema=False)
def visualizador(ruta: str):
    dist = C.FRONTEND_DIST
    if ruta.startswith(("api/", "central/")):
        raise HTTPException(404)
    archivo = (dist / ruta).resolve()
    if ruta and archivo.is_file() and dist.resolve() in archivo.parents:
        cache = "public, max-age=31536000, immutable" if ruta.startswith("assets/") else "no-cache"
        return FileResponse(archivo, headers={"Cache-Control": cache})
    if (dist / "index.html").exists():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
    raise HTTPException(503, "Falta compilar el visualizador: cd frontend && npm run build")
