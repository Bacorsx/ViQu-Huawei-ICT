"""Comparación reglas vs pronóstico (herramientas/comparar_reglas.py): la racha que llega al cruce del rojo."""
import numpy as np

from herramientas.comparar_reglas import _inicio_continuo, _racha_max


def test_racha_que_llega_al_cruce():
    a = np.array([0, 1, 1, 0, 1, 1, 1, 0], bool)
    assert _inicio_continuo(a, 7) == 4          # la racha 4–6 llega sin cortes al cruce (índice 7)
    assert _inicio_continuo(a, 3) == 1


def test_sin_aviso_y_aviso_en_el_cruce():
    assert _inicio_continuo(np.array([0, 0, 0], bool), 2) is None
    assert _inicio_continuo(np.array([0, 0, 1], bool), 2) == 2   # se enciende justo en el cruce: 0 min antes


def test_racha_maxima():
    assert _racha_max(np.array([1, 0, 1, 1, 1, 0], bool)) == 3
    assert _racha_max(np.array([], bool)) == 0
