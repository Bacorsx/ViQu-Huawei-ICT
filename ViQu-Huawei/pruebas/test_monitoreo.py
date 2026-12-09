"""Monitoreo y análisis (central/red_equipos.py y /api/v1/monitoreo/*).

Permisos: la simulación en vivo la ven Analista y Tesista; topología, trama, conexiones y camino del dato, solo el
Tesista. El decodificador desarma el vector de ejemplo de docs/TRAMA.md y rechaza lo que no es una trama. El resto
revisa la forma de cada respuesta sin depender de que haya una corrida en marcha.
"""
import pytest
from fastapi import HTTPException

from central import api_v1
from central import red_equipos as R
from comun import telemetria as T
from pruebas.test_permisos_roles import _roles

EJEMPLO = "00010000002a6aad27c00fac00e0000e013b00480a1a7a4d"
SOLO_TESISTA = ["/monitoreo/topologia", "/monitoreo/tramas", "/monitoreo/decodificar", "/monitoreo/documento/{nombre}",
                "/monitoreo/camino"]


def test_vivo_lo_ven_analista_y_tesista():
    assert set(_roles("/monitoreo/vivo", "GET")) == {"analista", "tesista"}


@pytest.mark.parametrize("ruta", SOLO_TESISTA)
def test_partes_del_tesista(ruta):
    assert _roles(ruta, "GET") == ("tesista",)


@pytest.mark.parametrize("rol", ["jefatura", "cogrid", "cientifico"])
def test_otros_roles_no_entran(rol):
    with pytest.raises(HTTPException) as e:
        api_v1.exige(*_roles("/monitoreo/vivo", "GET"))({"rol": rol})
    assert e.value.status_code == 403


def test_decodifica_el_vector_del_manual():
    d = R.decodificar(EJEMPLO)
    assert d["node_id"] == 1 and len(d["campos"]) == 9
    assert sum(c["largo"] for c in d["campos"]) == T.LARGO_MENSAJE
    assert all(c["color"] for c in d["campos"])
    assert d["aire"]["via_repetidor_b"] >= d["aire"]["reticulum_b"]


def test_mac_de_una_trama_armada_con_la_clave_del_nodo():
    import config as C
    clave = T.derivar_clave_nodo(bytes.fromhex(C.CLAVE_MAESTRA_HEX), 1)
    lect = T.decodificar(bytes.fromhex(EJEMPLO), clave) if R.decodificar(EJEMPLO)["mac_ok"] else None
    msg = T.codificar(lect, clave) if lect else None
    if msg is None:
        pytest.skip("el vector del manual usa otra clave maestra")
    assert R.decodificar(msg.hex())["mac_ok"] is True
    alterada = bytearray(msg)
    alterada[9] ^= 0xFF
    assert R.decodificar(bytes(alterada).hex())["mac_ok"] is False


@pytest.mark.parametrize("malo", ["zz", "0001", EJEMPLO + "00"])
def test_rechaza_lo_que_no_es_trama(malo):
    with pytest.raises(ValueError):
        R.decodificar(malo)


def test_documentos():
    t = R.documento("trama")
    assert t["markdown"].startswith("# Trama") and "colores" in t
    h = R.documento("hardware")
    assert set(h["piezas"]) == {"sensor", "repetidor", "gateway"}
    assert all(p["precio_clp"] >= 0 for p in h["piezas"]["sensor"])


def test_topologia_lista_todos_los_equipos():
    import config as C
    t = R.topologia()
    assert {e["id"] for e in t["equipos"]} == set(C.NODOS)
    assert t["radio"]["pire_dbm"] <= t["radio"]["pire_max_dbm"]
    assert len(t["pila"]) == 4
    for e in t["enlaces"]:
        assert e["perfil"] is None or len(e["perfil"]) <= 170


def test_vivo_tiene_forma_estable():
    v = R.vivo()
    for k in ("activa", "nodos", "medido", "umbrales", "piezas", "fase"):
        assert k in v
    assert v["umbrales"]["rojo_cm"] > v["umbrales"]["amarillo_cm"]
    for n in v["nodos"]:
        assert n["rol"] in ("sensor", "relay") and n["config"]["ruta"][-1] == "gateway"


def test_camino_cubre_toda_la_app():
    c = R.camino()
    ids = [e["id"] for e in c["etapas"]]
    assert ids == ["escenario", "nodos", "aire", "gateway", "troncal", "bronce", "plata", "oro", "modelo", "api", "vistas"]
    assert all(e["salud"] in ("ok", "aviso", "falla", "inactivo") for e in c["etapas"])
    assert all(i["salud"] in ("ok", "aviso", "falla", "inactivo") for i in c["indicadores"])
    if c["recorrido"]:
        assert c["recorrido"]["pasos"][0]["desde_medicion_s"] == 0


def test_edad_legible():
    assert R._edad_txt(None) == "—"
    assert R._edad_txt(30) == "30 s"
    assert R._edad_txt(600) == "10 min"
    assert R._edad_txt(3 * 86400) == "3 d"
