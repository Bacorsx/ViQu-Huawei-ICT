"""Análisis histórico de la lluvia (central/historico.py): tormentas, eventos regionales, Gumbel, etiquetas y umbrales."""
import numpy as np
import pandas as pd
import pytest
from scipy import stats

from central import historico as H


def _horaria(codigo, inicio, mm):
    ts = pd.date_range(inicio, periods=len(mm), freq="1h", tz="UTC")
    return pd.DataFrame({"codigo": codigo, "ts": ts, "mm": mm})


def test_tormentas_se_separan_por_horas_secas_y_filtran_las_chicas():
    mm = [2, 5, 4, 0, 1] + [0] * 10 + [8, 7] + [0] * 10 + [1, 1]      # 12 mm, luego 15 mm, luego 2 mm (no cuenta)
    t = H.tormentas(_horaria("A", "2020-06-01", mm), seco_h=6, min_mm=10)
    assert len(t) == 2
    assert t["total_mm"].tolist() == [12, 15]
    assert t.iloc[0]["horas"] == 5 and t.iloc[0]["i1h_mm"] == 5 and t.iloc[0]["i3h_mm"] == 11
    assert t.iloc[1]["i_media_mm_h"] == pytest.approx(7.5)


def test_eventos_regionales_agrupan_tormentas_que_se_traslapan():
    h = pd.concat([_horaria("A", "2020-06-01 00:00", [5, 5, 5]), _horaria("B", "2020-06-01 02:00", [6, 6]),
                   _horaria("A", "2020-06-10 00:00", [12])])
    t = H.tormentas(h, seco_h=6, min_mm=10)
    ids = H.eventos_regionales(t, seco_h=6)
    assert ids.nunique() == 2
    assert ids[t["codigo"] == "B"].iloc[0] == "2020-06-01"


def test_gumbel_recupera_los_parametros_y_el_retorno():
    x = stats.gumbel_r.rvs(20, 10, size=3000, random_state=1)
    g = H.gumbel(x)
    assert g["mu"] == pytest.approx(20, abs=1) and g["beta"] == pytest.approx(10, abs=1)
    assert g["p10_mm"] == pytest.approx(stats.gumbel_r.ppf(0.9, g["mu"], g["beta"]))
    assert H.periodo_retorno(g["p25_mm"], g["mu"], g["beta"]) == pytest.approx(25, rel=1e-6)
    assert H.periodo_retorno(1e6, g["mu"], g["beta"]) == H.T_MAX


def test_maximos_anuales_solo_anios_completos_y_cota_mensual():
    mensual = pd.DataFrame({"codigo": "A", "mes": pd.date_range("2010-01-01", periods=24, freq="MS"),
                            "mm": [1.0] * 11 + [4.0] + [1.0] * 5 + [30.0] + [1.0] * 6})
    mensual = mensual.drop(index=[13, 14, 15])                       # 2011 queda con 9 meses: incompleto
    diaria = pd.DataFrame({"codigo": "A", "dia": [pd.Timestamp("2011-06-03")], "mm": [22.0]})
    m = H.maximos_anuales(diaria, mensual, meses_min=10)
    assert m["anio"].tolist() == [2010]
    assert m["max_mm"].iloc[0] == 4.0                                # sin días descargados: el mayor mes es la cota


def test_etiquetas_por_distancia_y_fecha():
    t = pd.DataFrame({"codigo": ["A", "A", "B"],
                      "inicio": pd.to_datetime(["2026-07-16 10:00", "2025-07-01 00:00", "2026-07-16 10:00"], utc=True),
                      "fin": pd.to_datetime(["2026-07-18 20:00", "2025-07-02 00:00", "2026-07-18 20:00"], utc=True)})
    est = pd.DataFrame({"codigo": ["A", "B"], "lat": [-29.90, -30.60], "lon": [-71.20, -71.20]})
    ev = pd.DataFrame({"id": [7], "fecha": [pd.Timestamp("2026-07-18")], "lat": [-29.89], "lon": [-71.17]})
    e = H.etiquetar(t, est, ev, radio_km=25)
    assert e.tolist() == ["7", "", ""]                               # B está a ~80 km; la de 2025 no coincide en fecha


def test_contingencia_del_umbral():
    ev = pd.DataFrame({"con_evento": [True, True, False, False, False], "supera:X": [True, False, True, False, False]})
    r = H.evaluar_umbral(ev, "supera:X")
    assert (r["aciertos"], r["omisiones"], r["falsas_alarmas"], r["correctos_negativos"]) == (1, 1, 1, 2)
    assert r["deteccion"] == 0.5 and r["razon_falsas_alarmas"] == 0.5


def test_umbral_literatura_y_envolvente():
    t = pd.DataFrame({"horas": [10, 10], "i_media_mm_h": [7.0, 1.0], "evento_doc": ["1", ""]})
    assert H.supera(t, 14.82, -0.39).tolist() == [True, False]      # Caine a 10 h: 6,05 mm/h
    assert H.envolvente(t, -0.39) == pytest.approx(7.0 / 10 ** -0.39)


def test_entrenamiento_una_por_evento_la_estacion_mas_cercana_y_conserva_los_documentados():
    t = pd.DataFrame({"codigo": ["A", "B", "A", "A"], "evento": ["e1", "e1", "e2", "e3"], "km_piloto": [5, 2, 5, 5],
                      "total_mm": [50, 40, 12, 90], "i1h_mm": [5, 4, 3, 9], "evento_doc": ["", "", "3", ""],
                      "inicio": pd.to_datetime(["2020-01-01", "2020-01-01", "2021-01-01", "2022-01-01"], utc=True),
                      "fin": pd.to_datetime(["2020-01-02", "2020-01-02", "2021-01-02", "2022-01-02"], utc=True)})
    e = H.para_entrenamiento(t, None, None, max_n=2, radio_km=25)
    assert set(e["evento"]) == {"e2", "e3"}                          # cupo 2: el documentado y el de mayor total
    assert H.para_entrenamiento(t, None, None, max_n=10, radio_km=25).query("evento == 'e1'")["codigo"].item() == "B"


def test_entrenamiento_toma_la_secuencia_completa_del_evento():
    t = pd.DataFrame({"codigo": ["A", "A", "B"], "evento": ["e1", "e1", "e1"], "km_piloto": [5, 5, 9],
                      "total_mm": [20, 40, 99], "i1h_mm": [3, 15, 20], "evento_doc": ["", "1", ""],
                      "inicio": pd.to_datetime(["2026-07-16 00:00", "2026-07-19 00:00", "2026-07-16 00:00"], utc=True),
                      "fin": pd.to_datetime(["2026-07-17 00:00", "2026-07-20 00:00", "2026-07-17 00:00"], utc=True)})
    e = H.para_entrenamiento(t, None, None, max_n=10, radio_km=25).iloc[0]
    assert (e["codigo"], e["total_mm"], e["i1h_mm"], e["evento_doc"]) == ("A", 60, 15, "1")
    assert e["fin"] - e["inicio"] == pd.Timedelta(days=4)            # de la primera tormenta a la última


def test_simulador_frente_a_eventos_documentados():
    t0 = pd.Timestamp("2026-01-01", tz="UTC")
    colocadas = [{"evento": "e1", "estacion": "A", "inicio": t0 + pd.Timedelta(hours=10), "horas": 20, "con_evento": True},
                 {"evento": "e2", "estacion": "A", "inicio": t0 + pd.Timedelta(hours=100), "horas": 20, "con_evento": False}]
    aluviones = {1: [{"i_llegada": 60 * 15}, {"i_llegada": 60 * 110}]}
    r = H.simulacion_vs_documentados(colocadas, aluviones, t0)
    assert (r["documentados_reproducidos"], r["aluviones_sin_registro"]) == (1, 1)


def test_representatividad_de_la_lluvia_por_distancia():
    """U17: la lluvia de una estación representa la de la quebrada solo a pocos km (config.HISTORICO)."""
    assert H.representatividad(2.0) == "local"
    assert H.representatividad(7.1) == "cercana"          # la estación CEAZA más cercana al piloto
    assert H.representatividad(24.9) == "regional"
    assert H.representatividad(None) == H.representatividad(float("nan")) == "desconocida"


def test_bandas_historicas_marcan_cada_tormenta_real_hasta_la_siguiente():
    from central.modelo import bandas_historicas
    hist = [{"inicio": "2001-01-01T00:00:00+00:00", "representatividad": "cercana"},
            {"inicio": "2001-01-05T00:00:00+00:00", "representatividad": "regional"}]
    ts = pd.Series(pd.to_datetime(["2000-12-31", "2001-01-02", "2001-01-06"], utc=True))
    assert list(bandas_historicas(ts, hist)) == ["", "cercana", "regional"]
