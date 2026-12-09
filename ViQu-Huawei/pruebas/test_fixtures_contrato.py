"""Las fixtures del modo demo (frontend/public/demo, herramientas/grabar_contrato.py) cumplen el contrato /api/v1:
así el mock del visualizador nunca se desvía del servidor."""
import json

import pytest
from pydantic import TypeAdapter

import config as C
from central import contrato as K

DEMO = C.FRONTEND_DIST.parent / "public" / "demo"
pytestmark = pytest.mark.skipif(not (DEMO / "comun.json").exists(), reason="sin fixtures de demo")


def _leer(n):
    return json.loads((DEMO / f"{n}.json").read_text(encoding="utf-8"))


def test_comun_cumple_el_contrato():
    c = _leer("comun")
    K.Contexto(**c["contexto"])
    assert c["contexto"]["modo"] == "demo"
    TypeAdapter(list[K.Quebrada]).validate_python(c["quebradas"])
    K.Perfil(**c["perfil"])
    TypeAdapter(list[K.FuenteExternaAPI]).validate_python(c["fuentes"])
    K.Transporte(**c["transporte"])
    assert all("node_id" in f["properties"] for f in c["capas"]["capas"]["bajadas"]["features"])


@pytest.mark.parametrize("clave", ["normal", "intermedio", "catastrofico"])
def test_escenarios_cumplen_el_contrato(clave):
    e = _leer(clave)
    cuadros = TypeAdapter(list[K.Estado]).validate_python(e["cuadros"])
    TypeAdapter(list[K.Serie]).validate_python(e["series"])
    TypeAdapter(list[K.AlertaOperativa]).validate_python(e["alertas"])
    assert len(cuadros) > 100                                   # ~12 h en pasos de 5 min (≈ 30 s en la feria)
    peores = {c.peor for c in cuadros}
    if clave == "catastrofico":
        assert peores & {"AMARILLO", "ROJO", "ROJO_SC"}         # el escenario catastrófico sí escala
    if clave == "normal":
        assert peores <= {"VERDE", "GRIS"}
