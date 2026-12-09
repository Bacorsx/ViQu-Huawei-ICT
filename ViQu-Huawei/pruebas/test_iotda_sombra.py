"""Configuración del sitio desde Huawei Cloud IoTDA (sombra del dispositivo y properties/set), sin conexión real."""
import json

import pytest

import config as C
from comun import sitio as S
from gateway import huawei_iotda as H


class _Cli:
    def __init__(self):
        self.enviados = []

    def publish(self, tema, cuerpo, qos=0):
        self.enviados.append((tema, json.loads(cuerpo)))


def _pub(al_configurar):
    p = object.__new__(H.PublicadorIoTDA)                       # sin MQTT: solo la lógica de bajada
    p.device_id, p.secreto, p.al_configurar, p.registro, p.cli = "gw1", "", al_configurar, [], _Cli()
    return p


def test_propiedades_deseadas_de_set_y_de_la_sombra():
    t = H.temas_bajada("gw1")
    set_ = t["set"].replace("#", "request_id=abc")
    assert H.propiedades_deseadas(set_, {"services": [{"properties": {"sitio": {"id": "x"}}}]}) == {"sitio": {"id": "x"}}
    sombra = t["sombra_resp"].replace("#", "request_id=1")
    cuerpo = {"shadow": [{"desired": {"properties": {"isoterma": {"serie": []}}}, "reported": {"properties": {"a": 1}}}]}
    assert H.propiedades_deseadas(sombra, cuerpo) == {"isoterma": {"serie": []}}
    assert H.propiedades_deseadas("$oc/devices/gw1/sys/messages/down", {"services": []}) == {}
    assert H.request_id(set_) == "abc"


def test_recibir_responde_el_set_con_el_resultado():
    p = _pub(lambda props: (False, ["propiedad no permitida: estado"]))
    ok, err = p.recibir("$oc/devices/gw1/sys/properties/set/request_id=r9", {"services": [{"properties": {"estado": "ROJO"}}]})
    assert not ok and p.registro[-1]["props"] == ["estado"]
    tema, resp = p.cli.enviados[-1]
    assert tema.endswith("/properties/set/response/request_id=r9") and resp["result_code"] == 1


@pytest.fixture
def sitio_restaurable(monkeypatch):
    for k in ("SITIO", "SITIO_EVIDENCIAS", "UMBRAL_REGIONAL_ACTIVO", "VELOCIDAD_FLUJO_MS"):
        monkeypatch.setattr(C, k, getattr(C, k))
    for k in ("UMBRAL_REGIONAL", "ISOTERMA_OPERACION", "ONDA", "ALERTA"):
        monkeypatch.setattr(C, k, json.loads(json.dumps(getattr(C, k))) if k != "ISOTERMA_OPERACION" else dict(getattr(C, k)))
    yield
    C.aplicar_sitio(S.cargar(C.SITIO_ID))


def test_aplicar_remoto_valida_antes_de_aplicar(sitio_restaurable):
    glaciar = dict(S.cargar("santa-gracia"), id="prueba-glaciar", tipo_fenomeno="glaciar", umbral_regional=None)
    ok, err = S.aplicar_remoto({"sitio": glaciar})
    assert ok and not err and C.SITIO_EVIDENCIAS == ("vecino", "subida") and not C.UMBRAL_REGIONAL_ACTIVO
    malo = dict(glaciar, tipo_fenomeno="desconocido")
    ok, err = S.aplicar_remoto({"sitio": malo})
    assert not ok and C.SITIO["tipo_fenomeno"] == "glaciar"            # el inválido no se aplicó
    ok, err = S.aplicar_remoto({"estado": "ROJO"})                     # la nube no puede poner un estado
    assert not ok and "no permitida" in err[0]


class _RedisFalso:
    def __init__(self):
        self.d = {}

    def set(self, k, v, ex=None):
        self.d[k] = v

    def get(self, k):
        return self.d.get(k)


def test_cache_redis_comparte_el_estado_del_gateway(tmp_path, monkeypatch):
    from comun import cache
    from gateway import estado_borde
    monkeypatch.setattr(C, "DATOS", tmp_path)
    monkeypatch.setattr(C, "DIR_VIVO", tmp_path / "vivo")
    r = _RedisFalso()
    cache.usar(r)
    try:
        import time
        estado_borde.publicar({"sensores": [], "t": time.time()})
        assert "viqu:estado_borde" in r.d
        (tmp_path / estado_borde.NOMBRE).unlink()                     # otro proceso: sin el archivo, lee de Redis
        assert estado_borde.leer()["vigente"]
        cache.usar(None)                                              # sin Redis: como antes
        assert cache.poner("x", {}) is False and estado_borde.leer() is None
    finally:
        cache.usar(None)
        cache._probado = False
