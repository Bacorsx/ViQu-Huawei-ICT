"""Gestión: calculadora de costos a 1/3/5/10 años, partes y nodos editables, desglose por quebrada, comuna y fase, y
beneficio por habitante protegido y por activo crítico (central/gestion.py)."""
import copy

import pytest

from central import gestion as G


@pytest.fixture
def cfg():
    return G.config_inicial()


def test_horizontes_y_coherencia_con_el_modelo_de_fases(cfg):
    r = G.calcular(cfg)
    assert set(r["horizontes"]) == {1, 3, 5, 10}
    assert r["horizontes"][1] < r["horizontes"][3] < r["horizontes"][5] < r["horizontes"][10]
    assert r["totales"]["quebradas"] == 45 and r["totales"]["sensores"] == 90
    assert r["anual"][-1]["acumulado"] == r["horizontes"][10]
    # suma por fase = total
    assert abs(sum(x["total_10"] for x in r["por_fase"]) - r["horizontes"][10]) <= len(r["por_fase"])
    assert abs(sum(x["total_10"] for x in r["por_comuna"]) - r["horizontes"][10]) <= len(r["por_comuna"])


def test_parte_modificada_y_agregada_cambian_el_costo(cfg):
    base = G.calcular(cfg)["horizontes"][10]
    c = copy.deepcopy(cfg)
    c["bom"]["sensor"].append({"funcion": "Cámara", "componente": "Cámara de trampa 4G", "clp": 90_000, "vida_anios": 3,
                               "cantidad": 1, "fuente": "usuario", "agregada": True})
    con_camara = G.calcular(c)
    assert con_camara["costo_equipo"]["sensor"] == G.calcular(cfg)["costo_equipo"]["sensor"] + 90_000
    # 90 sensores × (compra + recambios en los años 4, 7 y 10)
    assert con_camara["horizontes"][10] - base >= 90 * 90_000 * 4
    c2 = copy.deepcopy(cfg)
    c2["bom"]["sensor"][0]["cantidad"] = 2
    assert G.calcular(c2)["costo_equipo"]["sensor"] > G.calcular(cfg)["costo_equipo"]["sensor"]


def test_nodos_por_quebrada_y_fases_incluidas(cfg):
    c = copy.deepcopy(cfg)
    sg = next(f for f in c["inventario"] if f["id"] == "santa-gracia")
    sg["sensores"] = 3
    r = G.calcular(c)
    assert next(q for q in r["por_quebrada"] if q["id"] == "santa-gracia")["sensores"] == 3
    solo_piloto = G.calcular({**c, "fases": [1]})
    assert solo_piloto["totales"]["quebradas"] == 1 and [x["fase"] for x in solo_piloto["por_fase"]] == [1]
    c["inventario"].append({"id": "nueva", "quebrada": "Quebrada Nueva", "comuna": "Andacollo", "fase": 3, "quebradas": 1,
                            "sensores": 2, "repetidores": 1, "gateways": 1, "tipo_gateway": "gateway_terreno",
                            "instalacion_sensor": 0, "instalacion_repetidor": 0, "instalacion_gateway": 0})
    assert "Andacollo" in {x["comuna"] for x in G.calcular(c)["por_comuna"]}


def test_valores_invalidos_no_rompen(cfg):
    c = copy.deepcopy(cfg)
    c["bom"]["sensor"][0]["clp"] = "abc"
    c["inventario"][0]["sensores"] = -5
    assert G.calcular(c)["horizontes"][10] > 0


def test_beneficio_por_habitante_y_activo(cfg):
    b = G.beneficio(cfg, 300)
    sg = next(q for q in b["quebradas"] if q["id"] == "santa-gracia")
    assert sg["poblacion_franja"] > 0 and sg["clp_hab_anio_10"] > 0
    assert sg["clp_hab_anio_1"] > sg["clp_hab_anio_10"]           # la inversión se diluye en el tiempo
    mas_ancha = G.beneficio(cfg, 1000)
    assert next(q for q in mas_ancha["quebradas"] if q["id"] == "santa-gracia")["poblacion_franja"] >= sg["poblacion_franja"]
    sin_educacion = G.beneficio(cfg, 300, {"educacion": 0})
    assert sin_educacion["resumen"][10]["puntos"] <= b["resumen"][10]["puntos"]
    assert all("INE" in f or "OpenStreetMap" in f or "geo/" in f for f in b["fuentes"])
