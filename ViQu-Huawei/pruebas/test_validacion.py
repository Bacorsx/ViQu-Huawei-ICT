"""Métricas de validación del informe (central/validacion.py), contrastadas con fórmulas conocidas."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from central import validacion as V  # noqa: E402


def test_kge_perfecto_y_sesgado():
    y = np.array([1.0, 3.0, 7.0, 2.0, 9.0])
    assert V.kge(y, y) == pytest.approx(1.0)
    assert V.kge(y, y * 2) == pytest.approx(1 - np.sqrt(0 + 1 + 1))        # r = 1, α = 2, β = 2


def test_auc_contra_sklearn():
    sk = pytest.importorskip("sklearn.metrics")
    rng = np.random.default_rng(3)
    y = rng.random(400) < 0.08
    s = np.round(y * 1.2 + rng.normal(0, 1, 400), 1)                        # con empates
    assert V._auc_roc(y, s) == pytest.approx(sk.roc_auc_score(y, s))
    assert V._auc_pr(y, s) == pytest.approx(sk.average_precision_score(y, s))


def test_matriz_y_criterios():
    real = np.array([10, 90, 95, 20, 85, 30])
    pred = np.array([12, 88, 60, 82, 90, 25])
    a = V.metricas_alerta(real, pred, 80)
    assert a["matriz"] == {"VP": 2, "FP": 1, "FN": 1, "VN": 2}
    assert a["tasa_falsos_negativos"] == pytest.approx(1 / 3) and a["precision"] == pytest.approx(2 / 3)
    c = V.evaluar_criterios({"NSE": 0.8, "KGE": 0.6, "PBIAS_pct": -4.0}, a)
    assert c["NSE"]["cumple"] and not c["KGE"]["cumple"] and c["PBIAS_abs_pct"]["cumple"]
    assert c["tasa_falsos_negativos"]["cumple"] is False
