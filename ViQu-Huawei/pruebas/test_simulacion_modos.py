"""Modos de la simulación (escenario, 1:1 con CEAZA-Met, catástrofe documentada), situación del terreno, historia
en fechas antiguas, revisión previa del instalador y descargas de la app."""
import io
import json

import numpy as np
import pandas as pd
import pytest

from herramientas import mover_historia
from simulacion import catastrofes as K
from simulacion import clima_vivo as CV
from simulacion import escenario as E
from simulacion import terreno as TE

AHORA = pd.Timestamp("2026-11-08 12:00", tz="UTC")


# ----------------------------------------------------------------------------- terreno
def test_terreno_normaliza_y_da_parametros():
    t = TE.normalizar({"suelo": "saturado", "isoterma": "xx", "fallas": ["radar_n03", "otra"]})
    assert t == {"suelo": "saturado", "isoterma": "normal", "cauce": "limpio", "fallas": ["radar_n03"]}
    p = TE.parametros(t)
    assert p["theta"] == 36.0 and p["escorrentia"] == 1.0 and p["umbral_mm_1h"] == 9.0
    assert TE.radares_con_falla(t) == {3}
    assert "suelo saturado" in TE.resumen(t)


def test_suelo_saturado_e_isoterma_alta_suben_mas_el_nivel():
    seco = E.generar_vivo(AHORA, 24, "lluvia", terreno={"suelo": "seco"})
    malo = E.generar_vivo(AHORA, 24, "lluvia", terreno={"suelo": "saturado", "isoterma": "alta", "cauce": "obstruido"})
    assert len(seco) == len(malo) == 24 * 60
    assert malo["nivel_n01"].max() > seco["nivel_n01"].max() + 10


def test_seguir_desde_un_minuto_conserva_el_estado():
    """Al recalcular en plena corrida se parte del suelo y del reservorio de ese minuto (sin saltos)."""
    a = E.generar_vivo(AHORA, 12, "tormenta")
    i = 6 * 60
    ini = {n: {"theta": float(a[f"humedad_n{n:02d}"].iat[i - 1]), "S": float(a[f"reservorio_n{n:02d}"].iat[i - 1])}
           for n in E.PARAMS_SITIO}
    b = E.generar_vivo(a["ts"].iat[i], 6, "seco", inicial=ini)
    assert len(b) == 6 * 60 and "reservorio_n01" in b.columns
    assert abs(b["humedad_n01"].iat[0] - a["humedad_n01"].iat[i - 1]) < 1.0
    assert abs(b["nivel_n01"].iat[0] - a["nivel_n01"].iat[i - 1]) < 3.0


# ----------------------------------------------------------------------------- catástrofes documentadas
def test_catastrofes_tienen_fuentes_y_cronologia_en_su_ventana():
    fu = K.fuentes()
    assert len(K.eventos()) >= 3
    for eid, e in K.eventos().items():
        ev = K.evento(eid)
        assert ev["inicio_ts"] < ev["fin_ts"] and e["resumen"] and e["lugar"]
        ts = [h["ts"] for h in K.cronologia(eid)]
        assert ts == sorted(ts) and len(ts) >= 3
        for h in K.cronologia(eid):
            assert ev["inicio_ts"] <= h["ts"] <= ev["fin_ts"], (eid, h["t"])
            assert h["precision"] and h["hecho"] and h["fuentes"]
            assert all(f in fu for f in h["fuentes"]), (eid, h["fuentes"])
        for d in e.get("despues", []):
            assert all(f in fu for f in d["fuentes"])
    for f in fu.values():
        assert f["url"].startswith("http") and f["medio"] and f["fecha"]


def test_reproducir_catastrofe_con_lluvia_real(monkeypatch):
    """La lluvia del evento se aplica a la quebrada piloto; con mucha lluvia se forma el aluvión."""
    eid = "2026-07-santa-gracia"
    ev = K.evento(eid)
    idx = pd.date_range((ev["inicio_ts"] - pd.Timedelta(hours=72)).floor("h"), ev["fin_ts"].floor("h"), freq="h", tz="UTC")
    lluvia = pd.Series(0.0, index=idx)
    lluvia[(idx >= ev["inicio_ts"] + pd.Timedelta(hours=40)) & (idx < ev["inicio_ts"] + pd.Timedelta(hours=52))] = 20.0
    monkeypatch.setattr(K, "lluvia_horaria", lambda e: (lluvia, ["prueba"]))
    horas = (ev["fin_ts"] - ev["inicio_ts"]) / pd.Timedelta(hours=1)
    df = E.generar_vivo(ev["inicio_ts"], horas, modo="catastrofe", evento=eid)
    assert df["ts"].iat[0] == ev["inicio_ts"] and df.attrs["modo"] == "catastrofe"
    assert df.attrs["info"]["total_mm"] == pytest.approx(20.0 * 12)
    assert df.attrs["aluviones"][1], "con 20 mm/h (12 mm/h en N01) durante 12 h se forma un aluvión"


# ----------------------------------------------------------------------------- CEAZA-Met en vivo (sin red)
def test_clima_vivo_lee_dia_por_dia(monkeypatch, tmp_path):
    sitio = {"estaciones_ceaza": [{"codigo": "AAA", "nombre": "Prueba", "d_piloto_km": 5.0},
                                  {"codigo": "LEJ", "nombre": "Lejos", "d_piloto_km": 90.0}]}
    monkeypatch.setattr(CV, "estaciones_cercanas",
                        lambda: [e for e in sitio["estaciones_ceaza"] if e["d_piloto_km"] <= CV.RADIO_KM])
    CV._DIAS.clear()
    pedidos = []

    def falso(params, timeout=30):
        pedidos.append(params)
        if params["fn"] == "GetListaSensores":
            return "#\nAAA,AAAPP,Precipitación,mm\nAAA,AAATA,Temperatura del Aire,°C\n"
        d = params["fecha_inicio"]
        valor = (lambda h: 1.0 if h == 10 else 0.0) if params["s_cod"] == "AAAPP" else (lambda h: 15.0)
        filas = [f"{params['s_cod']},{d} {h:02d}:00:00,0,{valor(h)},0,100" for h in range(24)]
        return "#cabecera\n" + "\n".join(filas)

    monkeypatch.setattr(CV, "_get", falso)
    d = CV.leer(AHORA, horas=48)
    series = [p for p in pedidos if p["fn"] == "GetSerieSensor" and p["s_cod"] == "AAAPP"]
    assert all(p["fecha_inicio"] == p["fecha_fin"] for p in series) and len(series) >= 3   # un día por consulta
    assert d["estaciones"][0]["codigo"] == "AAA" and d["temp_c"] == 15.0
    assert d["lluvia"].sum() == pytest.approx(2.0)          # 1 mm a las 10:00 de cada uno de los 2 días completos
    monkeypatch.setattr(CV, "_get", lambda *a, **k: (_ for _ in ()).throw(OSError("sin red")))
    CV._DIAS.clear()
    with pytest.raises(ConnectionError):
        CV.leer(AHORA)


# ----------------------------------------------------------------------------- historia en fechas antiguas
def test_mover_historia_por_semanas_completas():
    d = mover_historia.dias_a_mover(pd.Timestamp("2026-04-15", tz="UTC"))
    assert d % 7 == 0
    destino = pd.Timestamp("2026-04-15", tz="UTC") - pd.Timedelta(days=d)
    assert abs((destino - mover_historia.DESTINO).days) < 7
    assert destino.weekday() == pd.Timestamp("2026-04-15").weekday()


# ----------------------------------------------------------------------------- descargas y revisión previa


def test_mover_historia_no_toca_si_ya_empieza_en_2000(monkeypatch):
    """Con corridas en vivo de 2026 después de la historia de 2000, no se mueve ni se borra nada."""
    monkeypatch.setattr(mover_historia, "rango", lambda: (pd.Timestamp("2000-04-19", tz="UTC"),
                                                          pd.Timestamp("2026-07-21", tz="UTC")))
    r = mover_historia.mover()
    assert r["movida"] is False and "2000-04-19" in r["motivo"]
