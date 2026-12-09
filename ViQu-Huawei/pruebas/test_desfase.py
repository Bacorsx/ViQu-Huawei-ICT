"""Tc como rango de fórmulas (H4) y desfase medido de la crecida entre sensores (U14)."""
import numpy as np
import pandas as pd
import pytest

import config as C
from herramientas import desfase as D
from herramientas.hidrografia import tiempos_concentracion


def test_tiempos_de_concentracion_son_un_rango_de_horas_en_santa_gracia():
    t = tiempos_concentracion(area_km2=947, largo_km=75, desnivel_cauce_m=2400, h_media_m=900)
    assert set(t) == {"california_kirpich", "giandotti", "temez"}
    assert all(v > 3 for v in t.values())                       # horas, no 15–60 min
    assert max(t.values()) / min(t.values()) > 1.3              # las fórmulas no coinciden: se informa el rango
    assert tiempos_concentracion(0, 0, 1, 1) == {}


def _onda(n=200, retardo=8, ruido=0.0, semilla=0):
    rng = np.random.default_rng(semilla)
    base = np.r_[np.zeros(40), np.linspace(0, 80, 30), np.linspace(80, 10, 60), np.full(n - 130, 10.0)]
    arriba = base + rng.normal(0, ruido, n)
    abajo = np.r_[np.zeros(retardo), base[:n - retardo]] * 0.8 + rng.normal(0, ruido, n)
    return arriba, abajo


def test_desfase_recupera_el_retardo_de_la_subida():
    a, b = _onda(retardo=8, ruido=0.3)
    d, c = D.desfase_min(a, b)
    assert d == 40 and c > 0.8                                  # 8 pasos de 5 min


def test_sin_subida_no_hay_desfase():
    assert D.desfase_min(np.ones(50), np.ones(50)) == (None, 0.0)


def test_medir_da_la_celeridad_con_los_km_del_cauce():
    a, b = _onda(retardo=8)
    ts = pd.date_range("2026-07-01", periods=len(a), freq="5min", tz="UTC")
    alerta = np.where(np.r_[a] > 40, "AMARILLO", "VERDE")
    serie = pd.concat([pd.DataFrame({"ts": ts, "node_id": 1, "nivel_cm": a, "alerta": alerta}),
                       pd.DataFrame({"ts": ts, "node_id": 3, "nivel_cm": b, "alerta": "VERDE"})])
    r = D.medir(serie, 1, 3)
    km = abs(C.NODOS[1]["km_desembocadura"] - C.NODOS[3]["km_desembocadura"])
    assert r["n_validos"] == 1 and r["desfase_min"] == 40
    assert r["celeridad_m_s"] == pytest.approx(km * 1000 / 2400, abs=0.01)


def test_no_escribe_datos_de_simulacion_sin_forzar(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "ONDA_SITIO", tmp_path / "onda.json")
    with pytest.raises(SystemExit):
        D.escribir({"celeridad_m_s": 2.9, "origen": "simulacion"})
    assert not (tmp_path / "onda.json").exists()


def test_una_sola_celeridad_para_el_simulador_y_la_llegada(monkeypatch, tmp_path):
    assert C.ONDA["celeridad_m_s"] == C.VELOCIDAD_FLUJO_MS            # antes: 3 m/s en la llegada y 5 en el simulador
    monkeypatch.setattr(C, "ONDA_SITIO", tmp_path / "onda.json")
    monkeypatch.setattr(C, "ONDA", dict(C.ONDA))
    monkeypatch.setattr(C, "VELOCIDAD_FLUJO_MS", C.VELOCIDAD_FLUJO_MS)
    (tmp_path / "onda.json").write_text('{"celeridad_m_s": 3.7, "fuente": "prueba"}', encoding="utf-8")
    C._aplicar_onda_sitio()
    assert C.ONDA["celeridad_m_s"] == C.VELOCIDAD_FLUJO_MS == 3.7 and "medido" in C.ONDA["etiqueta"]
    (tmp_path / "onda.json").write_text('{"celeridad_m_s": 99}', encoding="utf-8")
    C._aplicar_onda_sitio()                                             # fuera de rango: se ignora
    assert C.VELOCIDAD_FLUJO_MS == 3.7
