"""Perfiles de sitio del modelo de borde (comun/perfiles.py), maqueta virtual (simulacion/maqueta.py), calibración por
perfil (herramientas/calibrar_perfil.py) y pantalla del gateway (gateway/estado_borde.py → /api/v1/borde).

Lo central: el MISMO modelo sirve a la quebrada (perfil base: resultado idéntico al de siempre) y a la maqueta (las
variables pasan a las unidades de la quebrada con las escalas del perfil y el pronóstico vuelve a las del sitio).
"""
import json

import numpy as np
import pytest

import config as C
from central.modelo_borde import FEATURES_BORDE
from comun import perfiles as PF
from comun.mlp_numpy import MLP
from gateway import estado_borde
from gateway.capa_critica import CapaCritica
from gateway.inferencia_borde import Pronosticador, variables_estado
from simulacion import maqueta as MQ


def _mlp(semilla: int = 0) -> MLP:
    rng = np.random.default_rng(semilla)
    n, hs = len(FEATURES_BORDE), list(C.HORIZONTES_MIN)
    pesos = [rng.normal(0, 0.3, (n, 8)), rng.normal(0, 0.3, (8, len(hs)))]
    return MLP(pesos, [np.zeros(8), np.full(len(hs), 2.0)], np.zeros(n), np.ones(n), FEATURES_BORDE, hs,
               umbrales_cm={h: 80.0 for h in hs}, meta={"motor": "prueba"})


def _serie(perfil, n: int, paso_s: float, nivel=lambda i: 1.0 + 0.05 * i):
    niveles = [(i * paso_s, nivel(i)) for i in range(n)]
    lluvias = [(i * paso_s, 0.2) for i in range(n)]
    return niveles, lluvias, (n - 1) * paso_s


def test_perfiles_incluidos_y_escalas():
    q, m = PF.obtener("quebrada"), PF.obtener("maqueta")
    assert q.es_base and not m.es_base
    assert m.segundos_sitio(15) == pytest.approx(30)                 # 15 min de la quebrada = 30 s de la maqueta
    assert m.rojo_cm() == pytest.approx(12) and q.rojo_cm() == pytest.approx(80)
    assert q.etiqueta_horizonte(30) == "30 min" and "≈ 30 min" in m.etiqueta_horizonte(30)
    assert PF.obtener("maqueta-sede-la-serena").id == "maqueta"     # una maqueta sin JSON propio usa la incluida


def test_quebrada_da_lo_mismo_que_el_modelo_sin_perfil():
    """Perfil base sin calibración: el pronóstico es exactamente nivel + Δ del modelo (lo de siempre)."""
    mlp, q = _mlp(), PF.obtener("quebrada")
    niv, llu, t = _serie(q, 20, 300)
    v = variables_estado(niv, llu, t, q)
    p = Pronosticador(mlp, perfil=q, calibracion=None)
    p.calibracion = None
    out = p.pronosticar_x(v)
    d = mlp.predecir(np.array([[v[f] for f in FEATURES_BORDE]], np.float32))[0]
    for h, x in zip(out["horizontes"], d):
        assert h["nivel_pred_cm"] == pytest.approx(max(v["nivel_cm"] + x, 0), abs=0.06)
        assert h["umbral_cm"] == pytest.approx(80)


def test_maqueta_pasa_a_unidades_de_la_quebrada():
    """Con 130 s de historia (5 s por lectura) la maqueta ya tiene «60 min» de la quebrada; con 60 s, todavía no."""
    m = PF.obtener("maqueta")
    niv, llu, t = _serie(m, 27, 5.0)
    v = variables_estado(niv, llu, t, m)
    assert v is not None
    assert v["nivel_cm"] == pytest.approx(niv[-1][1] / m.escala_nivel)
    assert v["nivel_lag60"] == pytest.approx(niv[-25][1] / m.escala_nivel)   # 120 s antes = 24 lecturas atrás
    assert v["lluvia_15m_mm"] == pytest.approx(6 * 0.2 / m.escala_lluvia)     # 30 s → 6 lecturas
    assert variables_estado(*_serie(m, 12, 5.0)[:2], 55.0, m) is None


def test_pronostico_maqueta_en_cm_de_la_maqueta_y_explicacion_cierra():
    mlp, m = _mlp(1), PF.obtener("maqueta")
    niv, llu, t = _serie(m, 30, 5.0)
    v = variables_estado(niv, llu, t, m)
    p = Pronosticador(mlp, perfil=m, calibracion=None)
    p.calibracion = None
    out = p.pronosticar_x(v)
    assert out["perfil"] == "maqueta" and not out["calibrado"]
    h30 = next(h for h in out["horizontes"] if h["horizonte_min"] == 30)
    assert h30["umbral_cm"] == pytest.approx(80 * m.escala_nivel)
    assert h30["segundos_sitio"] == pytest.approx(60)
    e = out["explicacion"]
    pred = v["_nivel_sitio"] + e["base_cm"] + sum(e["aportes_cm"].values())     # completitud en cm de la maqueta
    h = next(x for x in out["horizontes"] if x["horizonte_min"] == e["horizonte_min"])
    assert pred == pytest.approx(h["nivel_pred_cm"], abs=0.05)


def test_calibracion_residual_y_no_adoptada(tmp_path, monkeypatch):
    mlp, m = _mlp(2), PF.obtener("maqueta")
    cal = {"adoptada": True, "horizontes": {str(h): {"a": 1.0, "b": 0.5, "umbral_cm": 9.0,
                                                    "residual": {"variables": ["nivel_cm"], "coef": [0.01]}}
                                            for h in C.HORIZONTES_MIN}}
    niv, llu, t = _serie(m, 30, 5.0, nivel=lambda i: 8.0 + 0.05 * i)   # lejos de 0 cm (el pronóstico se recorta en 0)
    v = variables_estado(niv, llu, t, m)
    sin = Pronosticador(mlp, perfil=m, calibracion=None)
    sin.calibracion = None
    con = Pronosticador(mlp, perfil=m, calibracion=cal)
    a, b = sin.pronosticar_x(v), con.pronosticar_x(v)
    for x, y in zip(a["horizontes"], b["horizontes"]):
        if x["nivel_pred_cm"] <= 0:
            continue
        assert y["nivel_pred_cm"] == pytest.approx(x["nivel_pred_cm"] + 0.5 + 0.01 * v["nivel_cm"], abs=0.02)
        assert y["umbral_cm"] == 9.0
    e = b["explicacion"]
    assert any(k.startswith("Ajuste del perfil") for k in e["aportes_cm"])
    # una calibración NO adoptada no se usa al pronosticar, pero se puede mostrar
    monkeypatch.setattr(PF, "DIR_CALIBRACIONES", tmp_path)
    PF.guardar_calibracion("maqueta", {**cal, "adoptada": False, "metrica": float("nan")})
    assert PF.calibracion("maqueta") is None
    guardada = PF.calibracion("maqueta", incluso_no_adoptada=True)
    assert guardada["adoptada"] is False and guardada["metrica"] is None    # NaN → null (JSON estricto)


def test_fisica_de_la_poza_llega_al_equilibrio_de_torricelli():
    g = MQ.Geometria()
    for bomba in (0.3, 0.7, 1.0):
        mq = MQ.MaquetaVirtual(g, ruido_cm=0)
        tr = MQ.Tramo("prueba", 300, bomba)
        for _ in range(int(300 / MQ.DT_FISICA)):
            mq.paso(tr)
        assert mq.e.h_poza_cm == pytest.approx(g.equilibrio_cm(bomba * g.caudal_bomba_max_l_s), abs=0.3)
    assert g.equilibrio_cm(0.42) > 12 > g.equilibrio_cm(0.29) > 6       # rojo con la bomba al máximo, amarillo al 70 %


def test_guion_llega_a_rojo_y_el_aluvion_apaga_n03():
    lecturas = list(MQ.recorrer(MQ.GUION, MQ.MaquetaVirtual(ruido_cm=0)))
    reales = [h for (_, _, _, h) in lecturas]
    assert max(reales) >= 12
    ultimos = lecturas[-1][2]
    assert MQ.N03 not in ultimos and MQ.N01 in ultimos and ultimos[MQ.N01]["trip"]


def test_sesion_azar_sigue_a_la_lluvia():
    rng = np.random.default_rng(3)
    lluvia = np.r_[np.zeros(20), np.ones(20), np.zeros(40)]
    b = MQ.hidrograma(lluvia, 0.2, 0.6, 40)
    assert b[19] == pytest.approx(0.2) and b[39] > b[25] > 0.25 and b[-1] < b[40]   # sube después de llover y baja
    tramos = MQ.sesion_azar(rng, minutos=5)
    assert tramos[0].nombre == "calma" and all(0.05 <= t.bomba <= 1 for t in tramos)


def test_pantalla_del_gateway_con_la_capa_critica(tmp_path):
    capa = CapaCritica(registrar=lambda r: None)
    seq = {}
    for t, _tr, lect, _h in MQ.recorrer(MQ.GUION[:1], MQ.MaquetaVirtual()):
        for reg in MQ.a_registros(lect, t, seq, {1: 300, 3: 250}):
            capa.procesar(reg)
    inst = estado_borde.instantanea(capa, None, extra={"maqueta": {"tramo": "normal"}})
    assert {s["codigo"] for s in inst["sensores"]} == {"N01", "N03"}
    assert inst["peor"] in ("VERDE", "AMARILLO", "ROJO", "ROJO_SC", "GRIS") and inst["modelo"]["disponible"] is False
    ruta = tmp_path / "estado_borde.json"
    assert estado_borde.publicar(inst, ruta)
    assert json.loads(ruta.read_text(encoding="utf-8"))["maqueta"]["tramo"] == "normal"


def test_semaforo_por_usb_para_el_gateway_en_notebook(monkeypatch):
    """VIQU_SEMAFORO=serial:COMx: una línea por cambio de estado; si el puerto falla, no frena nada y reintenta."""
    import sys
    import types
    from gateway.semaforo_local import Semaforo
    enviados = []

    class Puerto:
        def __init__(self, *a, **k):
            pass

        def write(self, b):
            enviados.append(b.decode())

    monkeypatch.setitem(sys.modules, "serial", types.SimpleNamespace(Serial=Puerto))
    s = Semaforo("serial:COM9")
    assert s.mostrar("VERDE") and s.mostrar("ROJO") and s.mostrar("ROJO") is None
    assert enviados == ["VERDE\n", "ROJO\n"]

    class Roto(Puerto):
        def write(self, b):
            raise OSError("desconectado")

    monkeypatch.setitem(sys.modules, "serial", types.SimpleNamespace(Serial=Roto))
    s2 = Semaforo("serial:COM9")
    s2.mostrar("AMARILLO")                      # no lanza
    assert s2.ultimo is None                     # el próximo cambio se vuelve a intentar


def test_api_borde_sin_gateway(monkeypatch):
    from central import api_v1
    monkeypatch.setattr(estado_borde, "leer", lambda: None)
    assert api_v1.borde()["disponible"] is False
    pf = api_v1.borde_perfiles()
    assert {p["id"] for p in pf["perfiles"]} >= {"quebrada", "maqueta"}


def test_calibrar_perfil_corto(monkeypatch, tmp_path):
    """La herramienta corre de punta a punta con pocas sesiones (sin guardar)."""
    from herramientas import calibrar_perfil as CP
    monkeypatch.setattr(CP.MLP, "cargar", classmethod(lambda cls, ruta: _mlp(4)))
    d = CP.calibrar("maqueta", n_sesiones=25, guardar=False, eco=lambda *a: None)
    assert set(d["horizontes"]) == {str(h) for h in C.HORIZONTES_MIN}
    assert isinstance(d["adoptada"], bool) and "guion" in d["validacion"]
