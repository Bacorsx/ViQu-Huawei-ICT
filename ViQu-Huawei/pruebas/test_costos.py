"""Costos por fase (central/costos.py): la lista de materiales coincide con docs/HARDWARE.md §7 y la proyección es coherente."""
from central import costos as K


def test_lista_de_materiales_y_topes():
    assert K.costo("sensor") == 344_790 and K.costo("repetidor") == 162_650          # cotización 2026-11-06
    assert K.costo("gateway_piloto") == 98_150 and K.costo("gateway_terreno") == 414_729
    conjunto = K.topes()[0]
    assert conjunto["costo"] == 852_230 and conjunto["costo"] > conjunto["tope"]   # decisión: se sigue el diagnóstico
    assert all(l[4] for e in K.EQUIPOS.values() for l in e[1])                     # cada precio dice de dónde sale


def test_proyeccion_por_fase():
    s = K.supuestos(1)
    df = K.proyectar(s)
    assert len(df) == 10 and df["acumulado"].is_monotonic_increasing
    assert df.loc[0, "equipos"] == 2 * K.costo("sensor") + K.costo("repetidor") + K.costo("gateway_piloto")
    assert (df.loc[1:, "equipos"] == 0).all()
    # la batería del sensor (vida 5 años) se repone al inicio del año 6, no antes
    bateria = 2 * 12_000 + 24_000
    assert df.loc[5, "recambios"] - df.loc[1, "recambios"] >= bateria
    r = K.resumen(s)
    assert r["total_1"] < r["total_5"] < r["total_10"]
    assert r["total_10"] == int(df["acumulado"].iloc[-1])


def test_las_fases_escalan():
    c = K.comparar()
    assert list(c["fase"]) == [1, 2, 3, 4]
    assert c["total_10"].is_monotonic_increasing
    s = K.supuestos(2)
    s["quebradas"] *= 2
    assert K.resumen(s)["inversion"] > K.resumen(K.supuestos(2))["inversion"]
