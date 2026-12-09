"""Herramientas de banco y terreno (rama ViQu-Huawei): de la simulación a los equipos reales."""
import json

import numpy as np
import pandas as pd
import pytest

import config as C
from herramientas import umbrales_sitio as U
from herramientas.banco import contraste, energia, enlace, geofono, humedad
from herramientas.banco.radar import decodificar


def test_radar_ejemplo_del_manual():
    trama = bytes.fromhex("F4F3F2F10400FD3BFE44F8F7F6F5")      # manual Hi-Link: 2033,87 mm
    d, resto = decodificar(b"\x00" + trama + trama[:6])
    assert d == [pytest.approx(2033.87, abs=0.01)] and resto == trama[:6]
    assert decodificar(resto + trama[6:])[0] == d


def test_contraste_con_regla():
    t = pd.date_range("2027-03-01", periods=600, freq="10s", tz="UTC")
    sensor = pd.DataFrame({"ts_utc": t.astype(str), "nivel_cm": 50 + 0.5 + np.random.default_rng(0).normal(0, 0.3, 600)})
    manual = pd.DataFrame({"ts_utc": t[::60].astype(str), "nivel_cm": 50.0})
    r = contraste.resumen(contraste.emparejar(sensor, manual))
    assert r["pares"] == 10 and r["sesgo_cm"] == pytest.approx(0.5, abs=0.2) and r["acepta"]


def test_enlace_pdr_y_margen():
    df = pd.DataFrame({"node_id": [3] * 9, "seq": [1, 2, 3, 5, 6, 7, 8, 9, 10], "rssi_dbm": np.linspace(-110, -100, 9),
                       "snr_db": 5.0, "saltos": 2})
    r = enlace.informe(df)[0]
    assert r["pdr"] == pytest.approx(0.9) and r["cerrado"] and r["margen_p10_db"] > 10


def test_energia_autonomia():
    t = pd.date_range("2027-03-01", periods=50, freq="1h", tz="UTC")
    r = energia.autonomia(pd.Series(t), pd.Series(3300 - 2.0 * np.arange(50)))
    assert r["pendiente_mv_h"] == pytest.approx(-2.0) and r["prueba_suficiente"] and r["cumple_48h"]


def test_geofono_umbrales_sobre_el_ruido():
    ruido = np.abs(np.random.default_rng(1).normal(0, 5, 50_000))
    r = geofono.proponer(ruido)
    assert r["amarillo_um_s"] > r["ruido_p999_um_s"] and r["rojo_um_s"] >= 4 * r["amarillo_um_s"]
    with pytest.raises(ValueError):
        geofono.proponer(ruido[:100])


def test_humedad_gravimetrica():
    d = pd.DataFrame({"lectura": [2800, 2500, 2200, 1900], "masa_seca_g": 150.0, "volumen_cm3": 100.0,
                      "masa_humeda_g": [155.0, 162.0, 170.0, 178.0]})
    r = humedad.calibrar(d)
    assert r["grado"] == 1 and r["RMSE_pct"] < 1.5 and r["theta_v_pct"][0] == 5.0
    assert r["coeficientes_mayor_a_menor"][0] < 0                    # más cuentas = suelo más seco


def test_umbrales_del_sitio(tmp_path, monkeypatch):
    seccion = pd.DataFrame({"x_m": [0, 2, 4, 6, 8], "cota_m": [111.0, 110.2, 110.0, 110.3, 111.2]})
    r = U.niveles(seccion, cota_dano_m=111.5, margen_cm=10)
    assert r["lecho_m"] == 110.0 and r["rojo_cm"] == 140.0 and r["amarillo_cm"] == 70.0
    monkeypatch.setattr(C, "SITIO_DIR", tmp_path)
    monkeypatch.setattr(C, "UMBRALES_SITIO", tmp_path / "umbrales.json")
    U.actualizar({"alerta": {"rojo": {"nivel_cm": 140.0}}}, "sección N03")
    u = U.actualizar({"vibracion": {"rojo": {"vib_um_s": 300.0}}}, "ruido N01")
    assert u["alerta"]["rojo"]["nivel_cm"] == 140.0 and u["vibracion"]["rojo"]["vib_um_s"] == 300.0
    assert u["fuente"] == "sección N03 · ruido N01"
    rojo_antes = C.ALERTA["rojo"]["nivel_cm"]
    try:
        assert C._aplicar_umbrales_sitio() == "sección N03 · ruido N01" and C.ALERTA["rojo"]["nivel_cm"] == 140.0
    finally:
        C.ALERTA["rojo"]["nivel_cm"] = rojo_antes
        C.VIBRACION["rojo"]["vib_um_s"] = 250


def test_semaforo_local_y_perfil_maqueta():
    from gateway.semaforo_local import Semaforo, luces
    assert luces("ROJO_SC") == {"verde": False, "amarillo": False, "rojo": True}
    assert luces("GRIS") == {"verde": False, "amarillo": False, "rojo": False}
    s = Semaforo("consola")
    assert s.mostrar("AMARILLO")["amarillo"] and s.mostrar("AMARILLO") is None     # solo actúa si cambia
    g = Semaforo("gpiod:gpiochip1:verde=5,amarillo=6,rojo=13")
    assert g.tipo == "gpiod" and g.lineas == {"verde": 5, "amarillo": 6, "rojo": 13}
    assert Semaforo("").mostrar("ROJO") is None
    import subprocess, sys
    out = subprocess.run([sys.executable, "-c", "import config as C; print(C.ALERTA['rojo']['nivel_cm'], C.SILENCIO['min_s'], "
                          "C.VENTANA_SUBIDA_S)"], capture_output=True, text=True, env={**__import__("os").environ, "VIQU_PERFIL": "maqueta"},
                         cwd=str(__import__("pathlib").Path(__file__).resolve().parents[1]))
    assert out.stdout.split() == ["12", "20", "30"]
