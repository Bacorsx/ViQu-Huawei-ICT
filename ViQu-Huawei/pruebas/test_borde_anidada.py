"""Validación anidada del modelo de borde: el umbral de cada pliegue externo se elige sin ver ese pliegue."""
import numpy as np
import pandas as pd

import config as C
from central import modelo_borde as MB

ROJO = C.ALERTA["rojo"]["nivel_cm"]


def _datos(n_bloques=12, por_bloque=60, crecidas=(1, 5, 9), semilla=0):
    rng = np.random.default_rng(semilla)
    n = n_bloques * por_bloque
    df = pd.DataFrame({f: rng.random(n) for f in MB.FEATURES_BORDE})
    df["bloque"] = np.repeat(np.arange(n_bloques), por_bloque)
    df["tiene_arriba"] = df["bloque"].astype(float)          # la columna lleva el bloque: así el espía sabe cuál vio
    fase = np.tile(np.linspace(0, np.pi, por_bloque), n_bloques)
    pico = np.where(df["bloque"].isin(crecidas), 140.0, 30.0)
    df["nivel_cm"] = pico * np.sin(fase)
    for m in C.HORIZONTES_MIN:
        df[f"obj_{m}min"] = pico * np.sin(np.minimum(fase + m / 300, np.pi)) - df["nivel_cm"]
    df["evento"] = df["nivel_cm"] > 12
    df["node_id"] = 1
    df["ts"] = pd.Timestamp("2026-01-01", tz="UTC") + pd.to_timedelta(np.arange(n) * 5, unit="min")
    return df


def test_umbral_interno_sin_rojo_usa_el_fisico():
    assert MB._umbral_interno(np.zeros(50, bool), np.linspace(0, 200, 50), ROJO) == ROJO


def test_las_crecidas_se_reparten_entre_pliegues():
    df = _datos()
    e = MB._bloques_con_rojo(df, ROJO)
    assert set(df.loc[e == 1, "bloque"]) == {1, 5, 9}


def test_anidada_no_entrena_con_el_pliegue_que_mide(monkeypatch):
    llamadas = []                                            # (bloques de entrenamiento, modelo)

    class Espia:
        def __init__(self, X, Y):
            self.vistos = set(X[:, MB.FEATURES_BORDE.index("tiene_arriba")].astype(int))
            self.medidos = set()
            self.media = Y.mean(0)

        def predecir(self, X):
            self.medidos |= set(X[:, MB.FEATURES_BORDE.index("tiene_arriba")].astype(int))
            return np.tile(self.media, (len(X), 1))

    def entrenar(X, Y, semilla=0):
        m = Espia(X, Y)
        llamadas.append(m)
        return m

    monkeypatch.setattr(MB, "_entrenar_sklearn", entrenar)
    r = MB.validar_anidado(_datos(), "sklearn", n_pliegues=3, n_internos=2, verbose=False)
    assert len(llamadas) == 3 * (2 + 1)                      # por pliegue externo: 2 internos + 1 final
    for f in range(3):
        grupo = llamadas[f * 3:(f + 1) * 3]
        externo = grupo[-1].medidos                          # el modelo final del pliegue predice el pliegue externo
        assert externo and all(not (m.vistos & externo) for m in grupo)
        for m in grupo[:-1]:                                 # los internos solo predicen bloques de entrenamiento
            assert not (m.medidos & externo)
    for h in C.HORIZONTES_MIN:
        x = r["metricas"][f"{h}min"]
        assert len(x["umbrales_por_pliegue_cm"]) == 3
        assert {"otros_pliegues", "optimista", "ic95"} <= set(x)
    assert r["bloques"] == 12 and r["bloques_con_crecida"] == 3


def test_anidada_con_sklearn_de_punta_a_punta():
    r = MB.validar_anidado(_datos(), "sklearn", n_pliegues=3, n_internos=2, verbose=False)
    m15 = r["metricas"]["15min"]
    assert 0 <= m15["deteccion"] <= 1 and np.isfinite(m15["MAE_cm"])
    assert r["por_evento"]["crecidas"] == 3
