"""Filtro de Kalman y capa crítica ante saltos bruscos de nivel (comun/kalman.py, gateway/capa_critica.py).

El frente de un aluvión es un salto brusco: la alerta no puede quedar retenida por el control de atípicos.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config as C  # noqa: E402
from comun.kalman import KalmanNivel, hay_respaldo  # noqa: E402
from gateway.capa_critica import CapaCritica  # noqa: E402

ALTURA = C.NODOS[1]["altura_sensor_cm"]


def filtro_estable(nivel=5.0, n=20, paso_s=300):
    kf = KalmanNivel(**C.KALMAN_FILTRO)
    for i in range(n):
        kf.paso(i * paso_s, nivel)
    return kf, n * paso_s


def test_salto_con_respaldo_se_acepta_en_la_misma_lectura():
    kf, t = filtro_estable()
    r = kf.paso(t, 120.0, corroborado=True)
    assert r["salto"] and not r["atipico"] and r["nivel_kf"] > 100


def test_salto_sin_respaldo_se_acepta_en_la_tercera_lectura_coherente():
    kf, t = filtro_estable()
    assert kf.paso(t, 120.0)["atipico"]
    assert kf.paso(t + 60, 124.0)["atipico"]
    r = kf.paso(t + 120, 127.0)
    assert r["salto"] and r["nivel_kf"] > 100


def test_rafaga_de_ecos_incoherentes_no_se_acepta():
    kf, t = filtro_estable()
    for i, z in enumerate((183.0, 252.0, 120.0, 210.0)):           # ecos al azar, todos hacia arriba
        assert kf.paso(t + 60 * i, z)["atipico"]


def test_eco_aislado_no_mueve_el_nivel():
    kf, t = filtro_estable()
    assert kf.paso(t, 250.0)["atipico"]
    r = kf.paso(t + 300, 5.0)
    assert not r["atipico"] and not r["salto"] and r["nivel_kf"] < 10


def test_ecos_en_sentidos_opuestos_no_confirman():
    kf, t = filtro_estable(nivel=50.0)
    assert kf.paso(t, 200.0)["atipico"]
    assert kf.paso(t + 60, 0.0)["atipico"]          # el segundo salto va al otro lado: sigue siendo eco


def test_respaldo():
    assert not hay_respaldo(0)
    assert hay_respaldo(vib_nivel=1) and hay_respaldo(vib_nivel=2) and hay_respaldo(trip_wire=True)


def _reg(seq, t, nivel, lluvia=0.0, vib=0):
    return {"node_id": 1, "seq": seq, "timestamp": t, "distancia_cm": int(ALTURA - nivel), "lluvia_mm": lluvia,
            "flags_txt": "", "vib_nivel": vib}


def _capa_estable(n=12):
    alertas = []
    cc = CapaCritica(registrar=alertas.append)
    for i in range(n):
        cc.procesar(_reg(i, i * 300, 5))
    return cc, alertas, n


def test_frente_de_aluvion_con_vibracion_da_rojo_sin_demora():
    cc, alertas, n = _capa_estable()
    vib = 1                                                     # solo el geófono: por sí solo sería amarillo
    r = cc.procesar(_reg(n, n * 300, 120, vib=vib))
    assert r["estado"] == "ROJO" and r["salto"] and r["nivel_crudo"] == 120
    assert alertas and alertas[-1]["estado"] == "ROJO"


def test_eco_no_alerta_aunque_llueva_y_un_salto_que_se_mantiene_si():
    cc, alertas, n = _capa_estable()
    r = cc.procesar(_reg(n, n * 300, 120, lluvia=0.4))         # las gotas son la fuente típica de ecos
    assert r["estado"] == "VERDE" and r["atipico"] and not alertas
    assert cc.procesar(_reg(n + 1, n * 300 + 60, 122))["estado"] == "VERDE"     # modo rápido: 1 min después
    r = cc.procesar(_reg(n + 2, n * 300 + 120, 124))
    assert r["estado"] == "ROJO" and r["salto"]
