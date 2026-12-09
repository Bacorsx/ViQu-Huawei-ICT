"""Conectar nodos nuevos (gateway/aprovisionar.py): registro, validación y paquete de firmware con su clave."""
import io
import zipfile

import pytest

import config as C
from gateway import aprovisionar as AP


@pytest.fixture
def registro(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "NODOS_REGISTRADOS", tmp_path / "nodos.json")
    monkeypatch.setattr(C, "NODOS", dict(C.NODOS_BASE))
    monkeypatch.setattr(AP, "_cargar_en_base", lambda: None)


NUEVO = {"rol": "sensor", "nombre": "Sensor Quebrada B · cabecera", "quebrada": "Quebrada B", "lat": -29.98,
         "lon": -71.10, "altura_sensor_cm": 280, "via": [2]}


def test_registra_y_quita(registro):
    nid = AP.registrar(NUEVO)
    assert nid == 4 and C.NODOS[4]["quebrada"] == "Quebrada B" and AP.registrados()[4]["via"] == [2]
    assert AP.siguiente_id() == 5
    AP.quitar(4)
    assert 4 not in C.NODOS and AP.registrados() == {}
    with pytest.raises(ValueError):
        AP.quitar(1)                                   # los del piloto no se quitan


def test_valida(registro):
    with pytest.raises(ValueError, match="Chile"):
        AP.registrar({**NUEVO, "lat": 10.0})
    with pytest.raises(ValueError, match="altura"):
        AP.registrar({**NUEVO, "altura_sensor_cm": 5})
    with pytest.raises(ValueError):
        AP.registrar({**NUEVO, "node_id": 2})          # no reemplaza un equipo del piloto


def test_paquete_de_firmware(registro):
    nid = AP.registrar({**NUEVO, "rol": "relay", "nombre": "Repetidor B"})
    z = zipfile.ZipFile(io.BytesIO(AP.paquete(nid)))
    nombres = z.namelist()
    ini = z.read(f"firmware_N{nid:02d}/platformio.ini").decode()
    assert f"default_envs = nodo_{nid:02d}" in ini and f"-DNODE_ID={nid}" in ini and "-DES_REPETIDOR=1" in ini
    assert AP.clave_nodo(nid) in ini                   # su clave, y solo la suya
    assert AP.clave_nodo(1) not in ini
    assert any(n.endswith("src/NodoApp.cpp") for n in nombres)
    assert not any("/lib/hal_sim/" in n or "/lib/radio_virtual/" in n for n in nombres)
