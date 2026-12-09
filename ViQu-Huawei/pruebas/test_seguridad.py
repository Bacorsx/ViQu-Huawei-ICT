"""Control de acceso desde fuera del equipo (central/seguridad.py) y API pública de datos con clave
(central/api_datos.py, comun/claves.py). Sin TestClient: se arman solicitudes ASGI a mano."""
import asyncio
import json

import pytest
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from central import api_datos, api_v1, seguridad
from central import contrato as K
from comun import claves


def _req(ruta="/api/v1/estado", ip="127.0.0.1", cabeceras=None, metodo="GET", esquema="http"):
    h = [(k.lower().encode(), v.encode()) for k, v in (cabeceras or {}).items()]
    return Request({"type": "http", "method": metodo, "path": ruta, "raw_path": ruta.encode(), "query_string": b"",
                    "headers": h, "client": (ip, 50000), "server": ("127.0.0.1", 8000), "scheme": esquema,
                    "root_path": ""})


def _pasar(req):
    async def siguiente(_):
        return PlainTextResponse("ok")
    return asyncio.run(seguridad.middleware(req, siguiente))


@pytest.fixture(autouse=True)
def _aislar(monkeypatch, tmp_path):
    monkeypatch.setattr(seguridad, "ACCESOS", tmp_path / "accesos.jsonl")
    monkeypatch.setattr(claves, "ARCHIVO", tmp_path / "claves.json")
    monkeypatch.setattr(api_v1, "REVOCADOS", tmp_path / "revocados.json")
    seguridad.LIMITE.limpiar()
    seguridad.BLOQUEO._f.clear()


def test_local_pasa_y_lleva_cabeceras():
    r = _pasar(_req())
    assert r.status_code == 200
    assert r.headers["x-frame-options"] == "DENY" and "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_remoto_por_tunel_sin_sesion_es_401_y_queda_registrado():
    r = _pasar(_req(cabeceras={"CF-Connecting-IP": "200.1.2.3"}))
    assert r.status_code == 401
    acc = seguridad.leer_accesos()
    assert acc["integro"] and acc["filas"][0]["ip"] == "200.1.2.3" and acc["filas"][0]["estado"] == 401


def test_remoto_con_sesion_pasa_y_la_portada_es_publica(monkeypatch):
    tok = api_v1._firmar({"nombre": "Ana", "rol": "cogrid", "exp": 9e12, "jti": "x1"})
    assert _pasar(_req(cabeceras={"CF-Connecting-IP": "200.1.2.3", "Authorization": f"Bearer {tok}"})).status_code == 200
    assert _pasar(_req("/api/v1/contexto", cabeceras={"CF-Connecting-IP": "200.1.2.3"})).status_code == 200


def test_cabecera_del_tunel_falsificada_desde_otra_ip_no_cuenta():
    """Solo se cree en CF-Connecting-IP si la conexión nace en este equipo (donde corre el túnel)."""
    req = _req(ip="10.0.0.9", cabeceras={"CF-Connecting-IP": "127.0.0.1"})
    assert seguridad.ip_real(req) == "10.0.0.9" and not seguridad.es_local(req)
    assert _pasar(req).status_code == 401


def test_docs_gateways_y_sistema_solo_locales():
    for ruta in ("/docs", "/openapi.json", "/central/bronze"):
        assert _pasar(_req(ruta, cabeceras={"CF-Connecting-IP": "200.1.2.3"})).status_code == 403
    # la instancia mTLS (https) sí recibe a los gateways
    assert _pasar(_req("/central/bronze", ip="190.5.5.5", esquema="https", metodo="POST")).status_code == 200


def test_recepcion_de_gateways_por_proxy_https_no_es_mtls():
    # nginx termina el HTTPS sin certificado de cliente y avisa con X-Forwarded-*: no puede pasar por mTLS
    for h in ({"X-Forwarded-For": "190.5.5.5", "X-Forwarded-Proto": "https"}, {"Forwarded": "for=190.5.5.5;proto=https"}):
        r = _pasar(_req("/central/bronze", ip="127.0.0.1", cabeceras=h, esquema="https", metodo="POST"))
        assert r.status_code == 403


def test_token_revocado_deja_de_servir():
    tok = api_v1._firmar({"nombre": "Ana", "rol": "cogrid", "exp": 9e12, "jti": "abc"})
    assert api_v1._leer_token(tok)
    api_v1.salir(f"Bearer {tok}")
    assert api_v1._leer_token(tok) is None


def test_bloqueo_tras_5_fallos(monkeypatch):
    monkeypatch.setattr(api_v1.usuarios, "usuarios", lambda: {"ana": {}})
    monkeypatch.setattr(api_v1.usuarios, "autenticar", lambda u, c: None)
    req = _req("/api/v1/sesion", cabeceras={"CF-Connecting-IP": "200.1.2.3"}, metodo="POST")
    for _ in range(5):
        with pytest.raises(HTTPException) as e:
            api_v1.sesion(K.SolicitudSesion(usuario="ana", clave="x"), req)
        assert e.value.status_code == 401
    with pytest.raises(HTTPException) as e:
        api_v1.sesion(K.SolicitudSesion(usuario="ana", clave="x"), req)
    assert e.value.status_code == 429


def test_modo_prototipo_no_se_acepta_desde_afuera(monkeypatch):
    monkeypatch.setattr(api_v1.usuarios, "usuarios", lambda: {})
    monkeypatch.setattr(api_v1.C, "SESION_LIBRE", True)
    with pytest.raises(HTTPException) as e:
        api_v1.sesion(K.SolicitudSesion(rol="analista"), _req("/api/v1/sesion", cabeceras={"CF-Connecting-IP": "1.2.3.4"}))
    assert e.value.status_code == 403
    assert api_v1.sesion(K.SolicitudSesion(rol="analista"), _req("/api/v1/sesion"))["rol"] == "analista"


def test_claves_de_api_y_limite():
    cid, clave = claves.crear("Municipio de prueba", limite_min=3)
    assert claves.validar(clave)["id"] == cid and claves.validar(clave + "x") is None
    assert "hash" in json.loads(claves.ARCHIVO.read_text(encoding="utf-8"))[cid]
    assert clave not in claves.ARCHIVO.read_text(encoding="utf-8")       # nunca en claro
    req = _req("/api/datos/v1/serie", ip="190.1.1.1")
    for _ in range(3):
        api_datos._consumidor(req, clave, exigir=True)
    with pytest.raises(HTTPException) as e:
        api_datos._consumidor(req, clave, exigir=True)
    assert e.value.status_code == 429
    with pytest.raises(HTTPException) as e:
        api_datos._consumidor(req, None, exigir=True)
    assert e.value.status_code == 401
    claves.revocar(cid)
    assert claves.validar(clave) is None


def test_salida_csv_y_json():
    r = api_datos._salida([{"ts": "2026-01-01T00:00:00", "nivel_cm": 3.2}], "csv", "x")
    assert r.media_type.startswith("text/csv") and "nivel_cm" in r.body.decode("utf-8")
    j = json.loads(api_datos._salida([{"a": 1}], "json", "x").body)
    assert j["datos"] == [{"a": 1}] and "licencia" in j
