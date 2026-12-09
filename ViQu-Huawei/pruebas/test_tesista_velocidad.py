"""Rol tesista (aspectos informáticos) y control de velocidad de la simulación desde la visualización."""
import pytest
from fastapi import HTTPException

from central import api, api_v1, oro, tesista


def test_tesista_entrega_las_tres_partes():
    m = tesista.medallon()
    assert set(m["capas"]) == {"bronce", "plata", "oro"} and len(m["proceso"]) == 3
    v = tesista.visualizacion(api.app)
    assert v["endpoints"] > 20 and v["esquemas"] > 20 and v["estado_bytes"] < 10_000
    s = tesista.simulacion()
    assert {"activa", "nodos", "proceso", "central"} <= set(s)


def test_rol_tesista_en_contrato_y_permisos():
    from central import contrato as K
    assert "tesista" in K.Rol.__args__
    tesista_ok = api_v1.exige("tesista", "analista")({"rol": "tesista"})
    assert tesista_ok["rol"] == "tesista"
    with pytest.raises(HTTPException):
        api_v1.exige("tesista", "analista")({"rol": "cogrid"})


def test_control_de_velocidad(monkeypatch):
    cambios = {}
    monkeypatch.setattr(oro, "simulacion", lambda: {"corriendo": True, "modo": "escenario", "factor": 60})
    from simulacion import control
    monkeypatch.setattr(control, "cambiar", lambda **kw: cambios.update(kw))
    monkeypatch.setattr(control, "control", lambda: {"factor": cambios.get("factor"), "pausa": cambios.get("pausa")})
    assert api_v1.sistema_control({"accion": "velocidad", "factor": 300})["factor"] == 300
    api_v1.sistema_control({"accion": "pausa"})
    assert cambios["pausa"] is True
    with pytest.raises(HTTPException):
        api_v1.sistema_control({"accion": "velocidad", "factor": 7})       # fuera de la lista
    monkeypatch.setattr(oro, "simulacion", lambda: {"corriendo": True, "modo": "real", "factor": 1})
    with pytest.raises(HTTPException):
        api_v1.sistema_control({"accion": "velocidad", "factor": 60})      # el 1:1 corre a ×1
    monkeypatch.setattr(oro, "simulacion", lambda: {"corriendo": False})
    with pytest.raises(HTTPException):
        api_v1.sistema_control({"accion": "pausa"})
