"""Variables de sitio (comun/sitio.py): el ambiente se configura, no se programa."""
import json

import pytest

import config as C
from comun import sitio as S
from comun.isoterma import IsotermaOperativa, prob_regional_operativa
from gateway.capa_critica import CapaCritica

T0 = 1_789_732_800.0


def test_los_sitios_incluidos_son_validos_y_el_piloto_no_cambia_nada():
    assert all(not s["errores"] for s in S.listar())
    assert C.SITIO["id"] == "santa-gracia" and C.SITIO_EVIDENCIAS == ("lluvia", "vecino")
    assert C.UMBRAL_REGIONAL_ACTIVO and C.UMBRAL_REGIONAL["constante"] == -17.094
    assert C.ALERTA["rojo"]["nivel_cm"] == 80 and C.ISOTERMA_OPERACION["conservadora_m"] == 3000


def test_validar_detecta_errores_de_un_archivo():
    malo = {"id": "x y", "tipo_fenomeno": "tornado", "umbral_regional": "inventado", "celeridad_m_s": 40,
            "alerta": {"amarillo": {"nivel_cm": 90}, "rojo": {"nivel_cm": 80}}, "otra": 1}
    e = " ".join(S.validar(malo))
    for txt in ("id", "tipo_fenomeno", "umbral_regional", "celeridad", "amarillo mayor", "desconocido"):
        assert txt in e


def test_sin_umbral_regional_la_regla_se_apaga(monkeypatch):
    monkeypatch.setattr(C, "UMBRAL_REGIONAL_ACTIVO", False)
    assert prob_regional_operativa(80, 40, IsotermaOperativa().valor(T0)) == (None, None)


def _rojo_sin_lluvia(capa, nid):
    alto = C.NODOS[nid]["altura_sensor_cm"]
    res = None
    niveles = [5] * 4 + list(range(15, 140, 10))                   # crecida sostenida de 10 cm cada 5 min, sin lluvia
    for k, nivel in enumerate(niveles):
        res = capa.procesar({"node_id": nid, "seq": k, "timestamp": T0 + 300 * k, "distancia_cm": alto - nivel,
                             "lluvia_mm": 0.0, "vib_nivel": 0, "flags_txt": ""})
    return res


def test_crecida_sin_lluvia_se_confirma_solo_en_sitios_glaciares(monkeypatch):
    nid = next(n for n, d in C.NODOS.items() if d.get("rol") == "sensor")
    pluvial = _rojo_sin_lluvia(CapaCritica(registrar=lambda r: None), nid)
    assert pluvial["estado"] == "ROJO" and not pluvial["confirmado"]          # en Coquimbo: posible sensor dañado
    monkeypatch.setattr(C, "SITIO_EVIDENCIAS", S.TIPOS_FENOMENO["glaciar"]["evidencias"])
    glaciar = _rojo_sin_lluvia(CapaCritica(registrar=lambda r: None), nid)
    assert glaciar["estado"] == "ROJO" and glaciar["confirmado"]              # vaciamiento de lago: rojo confirmado
