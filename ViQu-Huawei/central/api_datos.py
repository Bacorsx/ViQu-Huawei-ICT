"""API pública de datos de ViQu (/api/datos/v1), de solo lectura, al estilo de los servicios web de CEAZA-Met y de
otras instituciones: GET con parámetros y respuesta en CSV o JSON, para que otros sistemas (municipios, SENAPRED,
investigadores) consuman los datos consolidados (capa Oro) sin entrar al visualizador.

  /api/datos/v1/estaciones                                   estaciones de la red (sin clave)
  /api/datos/v1/estado                                       estado actual por estación (sin clave)
  /api/datos/v1/serie?estacion=1&variable=nivel_cm&desde=…&hasta=…&formato=csv   (con clave)
  /api/datos/v1/alertas?desde=…&formato=csv                  cambios de alerta, sin el acta del COGRID (con clave)
  /api/datos/v1/catalogo                                     fuentes de datos que usa ViQu (sin clave)
  Documentación: /api/datos/docs

Clave: cabecera `X-API-Key` o parámetro `clave` (comun/claves.py). Límite por minuto según la clave; sin clave, 20.
"""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response

import config as C
from central import oro, seguridad
from comun import claves

app = FastAPI(title="ViQu · API pública de datos", version="1.0.0", docs_url="/docs", redoc_url=None,
              description="Datos consolidados (capa Oro) de la red ViQu: estaciones, estado, series y alertas. "
                          "Solo lectura. Apoyo a la decisión: no es un sistema de alerta a la población.")
LICENCIA = "Datos de ViQu (prototipo, TRL 3: simulados). Citar «ViQu – Vigía de Quebrada». Sin garantía."


def _consumidor(req: Request, clave: str | None, exigir: bool) -> dict:
    c = claves.validar(clave)
    if exigir and c is None:
        raise HTTPException(401, "Falta una clave de API válida (cabecera X-API-Key o parámetro clave)")
    ident, limite = (f"clave:{c['id']}", c["limite_min"]) if c else (f"anon:{seguridad.ip_real(req)}",
                                                                     claves.SIN_CLAVE_POR_MIN)
    if not seguridad.LIMITE.permitir(ident, limite):
        raise HTTPException(429, f"Límite de {limite} consultas por minuto superado")
    return c or {"id": None, "nombre": "anónimo"}


def _salida(filas: list[dict], formato: str, nombre: str):
    if formato == "csv":
        buf = io.StringIO()
        if filas:
            w = csv.DictWriter(buf, fieldnames=list(filas[0]), delimiter=",", lineterminator="\n")
            w.writeheader()
            w.writerows(jsonable_encoder(filas))
        return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="viqu_{nombre}.csv"'})
    return JSONResponse({"licencia": LICENCIA, "generado": datetime.now(timezone.utc).isoformat(), "datos":
                         jsonable_encoder(filas)})


def _clave(x_api_key: str | None, clave: str | None) -> str | None:
    return x_api_key or clave


@app.get("/v1/estaciones", summary="Estaciones de la red")
def estaciones(req: Request, formato: str = Query("json", pattern="^(json|csv)$"),
               x_api_key: str | None = Header(None), clave: str | None = None):
    _consumidor(req, _clave(x_api_key, clave), exigir=False)
    filas = [{k: e.get(k) for k in ("id", "codigo", "nombre", "rol", "quebrada_id", "posicion", "lat", "lon", "cota_m",
                                    "km_desembocadura", "tc_min")} for e in oro.estaciones()]
    return _salida(filas, formato, "estaciones")


@app.get("/v1/estado", summary="Estado actual por estación")
def estado(req: Request, formato: str = Query("json", pattern="^(json|csv)$"),
           x_api_key: str | None = Header(None), clave: str | None = None):
    _consumidor(req, _clave(x_api_key, clave), exigir=False)
    e = oro.estado()
    filas = [{"estacion": l["node_id"], "ts": l["frescura"]["ts"], "dato_viejo": l["frescura"]["vieja"],
              "severidad": l["severidad"], "senapred": l["senapred"], "nivel_cm": l["nivel_cm"],
              "tasa_cm_min": l["tasa_cm_min"], "lluvia_1h_mm": l["lluvia_1h_mm"], "saturacion_pct": l["saturacion_pct"],
              "modo": oro.modo()} for l in e["estaciones"]]
    return _salida(filas, formato, "estado")


@app.get("/v1/serie", summary="Serie de 5 minutos de una estación (requiere clave)")
def serie(req: Request, estacion: int, variable: str = "nivel_cm", desde: datetime | None = None,
          hasta: datetime | None = None, formato: str = Query("csv", pattern="^(json|csv)$"),
          x_api_key: str | None = Header(None), clave: str | None = None):
    _consumidor(req, _clave(x_api_key, clave), exigir=True)
    vs = [v for v in variable.split(",") if v in oro.SERIES][:6]
    if not vs:
        raise HTTPException(400, f"variable desconocida; disponibles: {', '.join(oro.SERIES)}")
    fin = hasta or oro.ahora()
    ini = desde or (fin - timedelta(hours=24))
    if fin - ini > timedelta(days=31):
        raise HTTPException(400, "como máximo 31 días por consulta")
    s = oro.serie(estacion, (fin - ini).total_seconds() / 3600, vs, hasta=fin)
    filas = [{"ts": t, **{v: s["variables"][v][i] for v in vs}} for i, t in enumerate(s["ts"])]
    return _salida(filas, formato, f"serie_{estacion}")


@app.get("/v1/alertas", summary="Cambios de alerta (requiere clave)")
def alertas(req: Request, desde: datetime | None = None, formato: str = Query("json", pattern="^(json|csv)$"),
            x_api_key: str | None = Header(None), clave: str | None = None):
    _consumidor(req, _clave(x_api_key, clave), exigir=True)
    d = oro._df("SELECT ts, node_id AS estacion, estado, cambio, confirmado FROM gold_alerta WHERE ts >= ? AND ts <= ? "
                "ORDER BY ts DESC LIMIT 2000", [desde or (oro.ahora() - timedelta(days=7)), oro.ahora()])
    return _salida(d.astype(object).where(d.notna(), None).to_dict("records"), formato, "alertas")


@app.get("/v1/catalogo", summary="Fuentes de datos que usa ViQu")
def catalogo(req: Request, x_api_key: str | None = Header(None), clave: str | None = None):
    _consumidor(req, _clave(x_api_key, clave), exigir=False)
    try:
        return json.loads((C.GEO / "catalogo_fuentes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"fuentes": []}
