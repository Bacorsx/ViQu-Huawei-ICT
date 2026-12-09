"""Contrato del visualizador (/api/v1): cada respuesta se valida contra su modelo Pydantic (central/contrato.py).

Se llaman las funciones del router directamente (sin servidor) sobre la base de pruebas.
"""
import json

import pytest
from pydantic import TypeAdapter

import config as C
from central import api_v1 as A
from central import capas, contrato as K, oro, protocolo
from comun import almacen

pytestmark = pytest.mark.skipif(not almacen.disponible(), reason="sin PostgreSQL")


def _valida(modelo, datos):
    return TypeAdapter(modelo).validate_python(datos)


def test_contexto_y_territorio():
    ctx = _valida(K.Contexto, A.contexto())
    assert ctx.modo in ("operativo", "simulacion") and ctx.ciclo_s == C.CICLO_S
    assert any(a.nivel == "quebrada" and a.activo for a in ctx.ambitos)
    qs = _valida(list[K.Quebrada], A.quebradas())
    sg = next(q for q in qs if q.id == "santa-gracia")
    assert {t.posicion for t in sg.tramos} == {"cabecera", "medio", "descarga"}
    assert {e.id for e in sg.estaciones} >= {1, 3}
    assert all(p.fuente.startswith("OpenStreetMap") for p in sg.puntos_impacto)   # nunca un punto inventado


def test_estado_liviano_y_coherente():
    e = _valida(K.Estado, oro.estado())
    assert len(json.dumps(A.jsonable_encoder(K.Estado(**oro.estado())))) < 10_000
    for l in e.estaciones:
        assert l.senapred == protocolo.SENAPRED[l.severidad]
        assert l.transporte.campo == "lora_rns"
        if l.frescura.edad_s is not None and l.frescura.edad_s > 6 * C.CICLO_S:
            assert l.severidad == "GRIS"                           # un dato viejo no afirma un estado


def test_eta_solo_aguas_abajo():
    q = oro.quebrada("santa-gracia")
    km = {p["id"]: p["km_desembocadura"] for p in q["puntos_impacto"]}
    for e in q["estaciones"]:
        for x in oro._eta(e["id"], e["km_desembocadura"], "santa-gracia"):
            assert km[x["punto_id"]] < e["km_desembocadura"] and x["minutos"] > 0


def test_perfil_series_y_capas():
    p = _valida(K.Perfil, oro.perfil("santa-gracia"))
    assert p.muestras[0].km == 0 and p.muestras[-1].km > 60
    assert p.muestras[-1].cota_m > p.muestras[0].cota_m                  # la cabecera está más alta
    s = _valida(list[K.Serie], A.series("1,3", 6))
    assert all(set(x.variables) == set(x.unidades) for x in s)
    d = capas.capas("santa-gracia")
    assert {"cauce", "bajadas", "estaciones", "impacto", "cuencas"} <= set(d["capas"])
    assert all(f["properties"]["orden"] <= 6 for f in d["capas"]["bajadas"]["features"])
    assert len(json.dumps(d)) < 600_000


def test_operacion_y_analista():
    _valida(list[K.AlertaOperativa], A.alertas(10))
    _valida(K.Protocolo, A.ver_protocolo())
    _valida(list[K.Evento], A.eventos(5))
    fs = _valida(list[K.FuenteExternaAPI], A.ver_fuentes())
    assert {"ceaza", "open-meteo", "prommra", "dga", "dmc", "senapred", "glofas", "gdacs"} <= {f.id for f in fs}
    assert next(f for f in fs if f.id == "senapred").estado == "referencia"    # sin conector falso
    _valida(K.Transporte, A.transporte())
    _valida(K.Calidad, A.calidad())


def test_sesion_firmada_y_roles(monkeypatch):
    monkeypatch.setattr(A.usuarios, "usuarios", lambda: {})
    monkeypatch.setattr(A.C, "SESION_LIBRE", True)
    s = A.sesion(K.SolicitudSesion(rol="analista", nombre="Ana"))
    assert A._leer_token(s["token"])["rol"] == "analista"
    assert A._leer_token(s["token"][:-1] + ("0" if s["token"][-1] != "0" else "1")) is None   # firma alterada
    with pytest.raises(A.HTTPException):
        A.exige("cogrid")({"rol": "analista"})
