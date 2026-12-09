"""Rama ViQu-Huawei: umbral F-beta, isoterma, umbral regional en el semáforo, modelo de borde e IoTDA."""
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

import config as C
from central.modelo import umbral_f1, umbral_fbeta, umbral_alerta
from comun.isoterma import isoterma_m
from comun.mlp_numpy import MLP
from comun.reglas import evaluar
from gateway import huawei_iotda as H
from gateway.capa_critica import CapaCritica
from gateway.inferencia_borde import Pronosticador, variables


def test_fbeta_2_detecta_mas_que_f1():
    rng = np.random.default_rng(0)
    real = rng.random(2000) < 0.05
    puntaje = real * rng.normal(1.0, 0.6, 2000) + rng.normal(0, 0.5, 2000)
    u1, u2 = umbral_f1(real, puntaje), umbral_fbeta(real, puntaje, 2.0)
    assert u2 <= u1                                                   # umbral más bajo → más detección
    assert (puntaje >= u2)[real].mean() >= (puntaje >= u1)[real].mean()
    assert umbral_alerta(real, puntaje) == umbral_fbeta(real, puntaje, C.MODELO_UMBRAL["beta"])


def test_isoterma_con_temperatura_y_sin_ella():
    assert isoterma_m(6.5, 1000) == pytest.approx(2000)               # 1.000 m + 6,5 °C / 6,5 °C/km
    assert isoterma_m(float("nan"), 1000) == C.UMBRAL_REGIONAL["isoterma_ref_m"]
    assert isoterma_m(100, 0) == C.ISOTERMA["max_m"]


def test_umbral_regional_da_amarillo_con_suelo_cargado():
    p = float(C.prob_flujo_regional(30, 20))                         # lluvia del día y del anterior
    assert p >= C.UMBRAL_REGIONAL["corte"]
    estado, motivos = evaluar(5, 0, 1.0, prob_flujo=p)               # la lluvia horaria sola daría verde
    assert estado == "AMARILLO" and "umbral regional" in motivos[0]
    assert evaluar(5, 0, 1.0, prob_flujo=0.1)[0] == "VERDE"


def _mlp(n_feat, horizontes=(15, 30, 60, 120)):
    rng = np.random.default_rng(1)
    capas = [n_feat, 8, len(horizontes)]
    W = [rng.normal(0, 0.1, (a, b)) for a, b in zip(capas, capas[1:])]
    b = [np.zeros(c) for c in capas[1:]]
    return MLP(W, b, np.zeros(n_feat), np.ones(n_feat), [f"f{i}" for i in range(n_feat)], list(horizontes),
               {15: 80, 30: 80, 60: 80, 120: 80})


def test_mlp_numpy_ida_y_vuelta(tmp_path):
    m = _mlp(5)
    x = np.arange(10, dtype=float).reshape(2, 5)
    m.guardar(tmp_path / "b.npz")
    m2 = MLP.cargar(tmp_path / "b.npz")
    assert np.allclose(m.predecir(x), m2.predecir(x)) and m2.umbrales_cm[60] == 80


def test_pronosticador_en_la_capa_critica():
    from central.modelo_borde import FEATURES_BORDE
    m = _mlp(len(FEATURES_BORDE))
    m.features = FEATURES_BORDE
    m.umbrales_cm = {15: 0.0, 30: 1e9, 60: 1e9, 120: 0.0}             # 15 min siempre rojo; 120 es solo tendencia
    alt = C.NODOS[3]["altura_sensor_cm"]
    cc = CapaCritica(registrar=lambda r: None, pronosticador=Pronosticador(m))
    r = None
    for i in range(16):
        r = cc.procesar({"node_id": 3, "seq": i, "timestamp": i * 300, "distancia_cm": alt - 10, "lluvia_mm": 0.0,
                         "flags_txt": "", "vib_nivel": 0})
    v = variables(cc, 3, 15 * 300)
    assert v is not None and set(FEATURES_BORDE) <= set(v)
    p = r["pronostico"]
    assert p["rojo"] and p["horizonte_min"] == 15 and p["backend"] == "numpy"
    assert [h["tendencia"] for h in p["horizontes"]] == [False, False, False, True]
    assert cc.pronostico[3]["rojo"]                                   # queda disponible para la vigilancia de silencio


def test_modelo_borde_entrena_con_sklearn(tmp_path, monkeypatch):
    from central import modelo_borde as MB
    rng = np.random.default_rng(2)
    n = 1200
    df = pd.DataFrame({f: rng.random(n) for f in MB.FEATURES_BORDE})
    df["nivel_cm"] = rng.uniform(0, 120, n)
    for m in C.HORIZONTES_MIN:
        df[f"obj_{m}min"] = 0.3 * df["lluvia_1h_mm"] * m / 15 + rng.normal(0, 1, n)
    df["bloque"] = np.arange(n) // 100
    df["evento"] = df["nivel_cm"] > 12
    monkeypatch.setitem(C.HUAWEI, "modelo_borde_dir", tmp_path)
    meta = MB.entrenar("sklearn", df=df, n_pliegues=3, verbose=False)
    assert (tmp_path / "borde.npz").exists() and meta["motor"].startswith("scikit-learn")
    assert set(meta["metricas"]) == {f"{m}min" for m in C.HORIZONTES_MIN}
    from gateway.inferencia_borde import cargar_pronosticador
    assert cargar_pronosticador("numpy").backend == "numpy"


def test_iotda_credenciales_y_carga():
    hora = datetime(2026, 11, 19, 15, 30, tzinfo=timezone.utc)
    c = H.credenciales("viqu_gw01", "secreto", hora)
    assert c["client_id"] == "viqu_gw01_0_0_2026111915" and c["usuario"] == "viqu_gw01" and len(c["clave"]) == 64
    assert H.tema("viqu_gw01") == "$oc/devices/viqu_gw01/sys/properties/report"
    import json
    msg = json.loads(H.carga({"node_id": 3, "timestamp": 0, "estado": "ROJO", "nivel_kf": 90.0, "sin_senal": True,
                              "pronostico": {"rojo": True, "horizonte_min": 30}}))
    props = msg["services"][0]["properties"]
    assert props["estado"] == "ROJO" and props["sin_senal"] and props["pronostico_horizonte_min"] == 30


def test_sin_iotda_configurado_no_hay_publicador():
    assert H.publicador_desde_entorno() is None


def test_gradientes_integrados_cumplen_completitud():
    m = _mlp(6)
    x = np.array([[3.0, -1.0, 0.5, 2.0, 0.0, 1.5]])
    for j in range(len(m.horizontes)):
        a = m.atribuciones(x, j, pasos=256)
        total = m.predecir(x)[0, j] - m.capas(np.zeros((1, 6), np.float32))[0, j]
        assert a.sum() == pytest.approx(total, abs=2e-3)


def test_pronostico_trae_explicacion_en_el_borde():
    from central.modelo_borde import FEATURES_BORDE
    from gateway.inferencia_borde import GRUPOS_BORDE
    assert {c for cols in GRUPOS_BORDE.values() for c in cols} == set(FEATURES_BORDE)   # cada variable en un grupo
    m = _mlp(len(FEATURES_BORDE))
    m.features = FEATURES_BORDE
    alt = C.NODOS[3]["altura_sensor_cm"]
    cc = CapaCritica(registrar=lambda r: None, pronosticador=Pronosticador(m))
    r = None
    for i in range(16):
        r = cc.procesar({"node_id": 3, "seq": i, "timestamp": i * 300, "distancia_cm": alt - 10, "lluvia_mm": 0.5,
                         "flags_txt": "", "vib_nivel": 0})
    e = r["pronostico"]["explicacion"]
    assert e["horizonte_min"] in (15, 30) and set(e["aportes_cm"]) == set(GRUPOS_BORDE) and "cm" in e["texto"]
