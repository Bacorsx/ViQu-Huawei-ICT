"""Red realista: presupuesto de enlace, pérdida por terreno, planificador de repetidores y respaldo satelital."""
import numpy as np
import pytest

import config as C
from comun import enlace_lora as EL
from gateway import enlace as SAT
from herramientas.planificar_red import Planificador


def test_presupuesto_en_espacio_libre():
    p = EL.presupuesto(10.0, 0.0, 10, tx_dbm=17, g_tx_dbi=3, g_rx_dbi=5, cables_db=1)
    fspl = 20 * np.log10(10) + 20 * np.log10(915) + 32.44
    assert p["rssi_dbm"] == pytest.approx(17 + 3 + 5 - 1 - fspl, abs=0.1)
    assert p["margen_db"] == pytest.approx(p["snr_db"] + 15, abs=0.1)        # límite de SF10 = −15 dB


def test_perfil_plano_sin_perdida_y_cresta_con_perdida():
    x = np.linspace(0, 10_000, 200)
    plano = np.r_[[150.0], np.full(198, 100.0), [150.0]]                    # antenas 50 m sobre el llano
    assert EL.perdida_terreno_db(x, plano)["perdida_db"] == 0.0
    cresta = plano.copy()
    cresta[100] = 200.0                                                     # loma que tapa la línea entre antenas
    t = EL.perdida_terreno_db(x, cresta)
    assert not t["linea_de_vista"] and t["perdida_db"] > 6


class _RelieveSintetico:
    """Valle plano a 0 m con una cordillera de 400 m en lon −71.10 y un cerro de 600 m en (−29.90, −71.10)."""

    def cota(self, lats, lons):
        lats, lons = np.atleast_1d(lats), np.atleast_1d(lons)
        z = np.where(np.abs(lons + 71.10) < 0.004, 400.0, 0.0)
        cerro = np.hypot(lats + 29.90, lons + 71.10) < 0.002
        return np.where(cerro, 600.0, z)


def _eq(id_, lat, lon, rol):
    return {"id": id_, "lat": lat, "lon": lon, "rol": rol, "nombre": f"e{id_}"}


def test_planificador_agrega_el_repetidor_que_salva_la_cordillera():
    pl = Planificador(_RelieveSintetico())
    gw = _eq(0, -29.95, -71.15, "gateway")
    sensor = _eq(1, -29.95, -71.05, "sensor")                              # al otro lado de la cordillera
    cerro = _eq(None, -29.90, -71.10, "relay")
    llano = _eq(None, -29.99, -71.20, "relay")                             # no ve al sensor
    assert not pl.ok(sensor, gw)
    reps, gws, rutas = pl.planificar([sensor], [llano, cerro], [gw])
    assert reps == [cerro] and [u["rol"] for u in rutas[1]] == ["sensor", "relay", "gateway"]


def test_sensor_sin_camino_queda_sin_cobertura():
    pl = Planificador(_RelieveSintetico())
    gw = _eq(0, -29.95, -71.15, "gateway")
    lejos = _eq(1, -29.95, -70.70, "sensor")                               # a ~45 km: fuera de distancia_max_km
    reps, gws, rutas = pl.planificar([lejos], [], [gw])
    assert 1 not in rutas


def test_red_del_piloto_planificada():
    """La red versionada (geo/red_piloto.json) cubre los dos sensores del piloto en ≤ 3 saltos."""
    from central import geo as mapa
    if C.FASE_RED != "piloto" or not mapa.red():
        pytest.skip("sin red planificada del piloto")
    cob = [c for q in mapa.red()["cobertura"].values() for c in q]
    assert {c["id"] for c in cob if c["cubierto"]} >= {1, 3}
    assert all(c["saltos"] <= C.RED["saltos_max"] and c["margen_min_db"] >= C.RED["margen_min_db"] for c in cob)


def test_mensaje_satelital_ida_y_vuelta_y_limite_de_340_bytes():
    sens = {1: {"estado": "ROJO", "nivel_cm": 182.4, "lluvia_mm_h": 12.34, "bateria_mv": 3290},
            3: {"estado": "AMARILLO", "nivel_cm": -3, "lluvia_mm_h": 0, "bateria_mv": None}}
    d = SAT.decodificar(SAT.codificar(SAT.TIPO_ALERTA, 1_800_000_000, sens))
    assert d["tipo"] == "alerta" and d["t"] == 1_800_000_000
    assert d["sensores"][1] == {"estado": "ROJO", "nivel_cm": 182, "lluvia_mm_h": 12.3, "bateria_mv": 3280}
    assert d["sensores"][3]["estado"] == "AMARILLO" and d["sensores"][3]["nivel_cm"] == -3
    muchos = {n: sens[1] for n in range(47)}
    assert len(SAT.codificar(SAT.TIPO_RESUMEN, 0, muchos)) <= C.SATELITE["max_bytes"]
    with pytest.raises(ValueError):
        SAT.codificar(SAT.TIPO_RESUMEN, 0, {n: sens[1] for n in range(48)})


def test_satelital_registra_y_respeta_disponibilidad(tmp_path):
    on = {"v": True}
    s = SAT.Satelital(tmp_path / "sat.jsonl", disponible=lambda: on["v"])
    assert s.enviar(SAT.TIPO_RESUMEN, 100, {1: {"estado": "VERDE", "nivel_cm": 5}})
    on["v"] = False
    assert not s.enviar(SAT.TIPO_ALERTA, 200, {1: {"estado": "ROJO", "nivel_cm": 90}})
    assert s.estado["mensajes"] == 1 and s.estado["fallidos"] == 1
    assert [m["tipo"] for m in SAT.recibidos(tmp_path / "sat.jsonl")] == ["resumen"]
    assert SAT.camino(False, False) == "4G" and SAT.camino(True, False) == "satélite"
    assert SAT.camino(True, True) == "sin enlace"


def test_placa_propia_no_necesita_powertimer():
    """docs/NODO_V2.md §3: con reposo de ~20 µA la diferencia con la powerTimer es ~1 % del consumo diario."""
    from simulacion.lote import consumo_diario_mah
    pt, v2, tb = (consumo_diario_mah(p) for p in ("tbeam_powertimer", "viqu_v2", "tbeam"))
    assert abs(v2 - pt) / pt < 0.02
    assert tb > 1.3 * pt                         # el T-Beam sin powerTimer sí gasta bastante más en reposo
