"""Caudal de la DGA: lector tolerante (herramientas/descarga_dga.py) y análisis de crecidas (central/historico.py)."""
import numpy as np
import pandas as pd
import pytest

from central import historico as H
from comun import almacen as A
from herramientas import descarga_dga as D

pg = pytest.mark.skipif(not A.disponible(), reason="sin PostgreSQL de prueba")

ARCHIVO_BNA = """REPORTE DE CAUDALES INSTANTÁNEOS;;;
Estación: RIO ELQUI EN ALGARROBAL;;;
Código BNA: 04320001-1;;;
;;;
Fecha;Hora;Altura (m);Caudal (m3/s)
11/05/2017;14:00;0,85;12,4
11/05/2017;14:15;0,90;13,0
11/05/2017;15:00;1,10;20,5
"""


def _cruda(texto: str) -> pd.DataFrame:
    filas = [l.split(";") for l in texto.strip().splitlines()]
    ancho = max(len(f) for f in filas)
    return pd.DataFrame([f + [""] * (ancho - len(f)) for f in filas])


def test_lector_reconoce_encabezado_codigo_y_unidades():
    cod, df = D.normalizar(_cruda(ARCHIVO_BNA))
    assert cod == "04320001-1"
    assert len(df) == 3
    assert df["altura_cm"].tolist() == pytest.approx([85, 90, 110])          # metros → cm
    assert df["caudal_m3s"].iloc[2] == pytest.approx(20.5)                     # coma decimal
    assert str(df["ts"].iloc[0]) == "2017-05-11 17:00:00+00:00"               # 14:00 de Chile: UTC−3 hasta el 14-05-2017
    h = D.horario(df)
    assert len(h) == 2 and h["caudal_max_m3s"].iloc[0] == pytest.approx(13.0)


def test_lector_formato_minimo_y_errores():
    cod, df = D.normalizar(_cruda("fecha_hora;caudal_m3s;altura_cm\n2017-05-11 14:00;12.4;85"), codigo="300040")
    assert cod == "300040" and df["altura_cm"].iloc[0] == 85                   # ya viene en cm
    with pytest.raises(D.FormatoNoReconocido):
        D.normalizar(_cruda("dia;valor\n1;2"))
    with pytest.raises(D.FormatoNoReconocido):
        D.normalizar(_cruda("fecha;temperatura\n11/05/2017;12"))


def test_crecida_recupera_retardo_recesion_y_ajuste():
    idx = pd.date_range("2017-05-10", periods=200, freq="1h", tz="UTC")
    p = np.zeros(200)
    p[30:40] = 5.0                                                             # 50 mm en 10 h
    q = 2.0 + 3.0 * H.reservorio(p, 12.0, 6)                                   # base 2 m³/s, k = 12 h, retardo 6 h
    r = H.crecida(pd.Series(p, idx), pd.Series(q, idx), area_km2=100.0)
    assert r["respuesta"] and r["caudal_base_m3s"] == pytest.approx(2.0)
    assert r["reservorio_lag_h"] == 6 and r["reservorio_k_h"] == pytest.approx(12.0, rel=0.15)
    assert r["nse"] > 0.99 and r["kge"] > 0.95
    assert r["recesion_h"] == pytest.approx(12.0, rel=0.15)
    vol = (q - 2.0).sum() * 3600
    assert r["coef_escorrentia"] == pytest.approx(vol / (0.050 * 100e6), rel=1e-6)


def test_sin_respuesta_no_ajusta():
    idx = pd.date_range("2017-05-10", periods=100, freq="1h", tz="UTC")
    p = np.zeros(100); p[10:12] = 1.0
    r = H.crecida(pd.Series(p, idx), pd.Series(np.full(100, 5.0), idx))
    assert not r["respuesta"] and np.isnan(r["nse"])


@pg
def test_carga_de_archivo_en_la_base(tmp_path):
    ruta = tmp_path / "algarrobal.csv"
    ruta.write_text(ARCHIVO_BNA, encoding="utf-8")
    r = D.cargar([ruta])
    assert r[0]["estacion"] == "300040" and r[0]["horas"] >= 1                 # BNA → código nacional
    fila = A.filas("SELECT caudal_max_m3s, provisorio FROM historico.caudal_horario WHERE codigo = '300040' "
                   "AND ts = '2017-05-11 17:00+00'")[0]
    assert fila["caudal_max_m3s"] == pytest.approx(13.0) and fila["provisorio"] is True
    A.ejecutar("DELETE FROM historico.caudal_horario WHERE codigo = '300040' AND ts < '2018-01-01'")
