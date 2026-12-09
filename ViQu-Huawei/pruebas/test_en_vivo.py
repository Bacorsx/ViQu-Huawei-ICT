"""Corrida en vivo: la red paso a paso (simulacion/lote.RedSimulada) y el medallón incremental (central/silver, gold)."""
import pandas as pd

import config as C
import pytest

from comun import almacen as A
from gateway.capa_critica import CapaCritica
from gateway.ingesta import Ingesta
from simulacion import escenario
from simulacion.lote import RedSimulada


def _red(seq=None):
    esc = escenario.generar_vivo(pd.Timestamp("2027-03-01"), 6, "lluvia")
    return RedSimulada(esc, Ingesta(archivo_seq=None), CapaCritica(registrar=lambda r: None), seq_inicial=seq)


def test_repetidor_apagado_sigue_por_otra_ruta():
    """Con la red planificada (gateway en Cerro Grande), apagar un repetidor no deja mudo a ningún sensor: hay ruta
    principal y de respaldo (herramientas/planificar_red.py). Sin plan, la red anterior solo tenía la ruta por N02."""
    from simulacion import lote
    red = _red()
    reps = frozenset(n for n, v in C.NODOS_BASE.items() if v["rol"] == "relay")
    regs = [r for i in range(120) for r in red.paso(i, reps)[0]]
    con_ruta_sin_repetidor = {n for n, r in lote.RUTAS.items() if len(r) == 2} | {
        n for n, r in lote.RUTAS_RESPALDO.items() if len(r) == 2}
    assert {r["node_id"] for r in regs} == con_ruta_sin_repetidor & {1, 3}
    regs = [r for i in range(120, 240) for r in red.paso(i)[0]]
    assert {r["node_id"] for r in regs} >= {1, 3}


def test_ruta_de_respaldo_si_falla_la_principal():
    from simulacion import lote
    con_respaldo = [n for n in lote.RUTAS_RESPALDO]
    if not con_respaldo:
        pytest.skip("la red sin planificar no tiene rutas de respaldo")
    red = _red()
    regs = [r for i in range(240) for r in red.paso(i)[0]]
    assert {r["node_id"] for r in regs} >= set(con_respaldo)


def test_sigue_la_secuencia_del_nodo():
    red = _red({1: 5000, 2: 900, 3: 7000})
    regs = [r for i in range(60) for r in red.paso(i)[0]]
    assert min(r["seq"] for r in regs if r["node_id"] == 1) == 5000


@pytest.mark.skipif(not A.disponible(), reason="sin PostgreSQL de prueba")
def test_medallon_incremental_no_toca_lo_anterior():
    from central import carga
    from central.gold import construir_gold
    from central.silver import construir_silver
    carga.preparar_base()
    carga.vaciar_simulacion()
    red = _red()
    regs = [r for i in range(red.n) for r in red.paso(i)[0]]
    corte = pd.Timestamp("2027-03-01 03:00", tz="UTC")
    viejos = [r for r in regs if r["timestamp"] < corte.timestamp()]
    carga.cargar_registros(viejos)
    construir_silver()
    construir_gold()
    antes = A.consultar("SELECT COUNT(*) AS n FROM gold_serie_5min WHERE ts < ?", [corte])["n"][0]
    carga.cargar_registros(regs)
    construir_silver(corte)
    r = construir_gold(corte)
    assert r["filas_5min"] > 0
    assert A.consultar("SELECT COUNT(*) AS n FROM gold_serie_5min WHERE ts < ?", [corte])["n"][0] == antes
    dup = A.consultar("SELECT COUNT(*) AS n FROM (SELECT node_id, ts FROM gold_serie_5min GROUP BY 1, 2 HAVING COUNT(*) > 1) d")
    assert dup["n"][0] == 0
