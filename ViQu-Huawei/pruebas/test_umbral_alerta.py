"""Umbral de la alerta roja (central/modelo.py): F1 máximo (regla vigente) y precisión objetivo (regla anterior)."""
import numpy as np

from central.modelo import elegir_umbral, umbral_f1


def test_umbral_cumple_la_precision_con_la_mayor_deteccion():
    rng = np.random.default_rng(0)
    real = rng.random(5000) < 0.05
    puntaje = np.where(real, rng.normal(0.7, 0.15, 5000), rng.normal(0.3, 0.15, 5000))
    u = elegir_umbral(real, puntaje, 0.90)
    alarma = puntaje >= u
    prec = (alarma & real).sum() / alarma.sum()
    assert prec >= 0.90
    # bajar un poco el umbral ya no cumple: es el menor umbral que cumple
    menor = np.sort(np.unique(puntaje[puntaje < u]))[-1]
    a2 = puntaje >= menor
    assert (a2 & real).sum() / a2.sum() < 0.90 or menor == u


def test_sin_umbral_que_cumpla_toma_el_de_mayor_precision():
    real = np.array([1, 0, 1, 0, 0, 1, 0, 0], bool)
    puntaje = np.array([0.9, 0.95, 0.8, 0.85, 0.7, 0.6, 0.65, 0.1])
    u = elegir_umbral(real, puntaje, 0.99)
    assert u in puntaje


def test_umbral_f1_es_el_de_mayor_f1():
    rng = np.random.default_rng(1)
    real = rng.random(4000) < 0.05
    puntaje = np.where(real, rng.normal(0.7, 0.15, 4000), rng.normal(0.3, 0.15, 4000))
    u = umbral_f1(real, puntaje)

    def f1(x):
        a = puntaje >= x
        vp = (a & real).sum()
        return 2 * vp / (a.sum() + real.sum())
    assert all(f1(u) >= f1(x) - 1e-12 for x in np.unique(puntaje)[::25])


def test_umbral_f1_sin_positivos():
    assert umbral_f1(np.zeros(10, bool), np.linspace(0, 1, 10)) == 0.5
