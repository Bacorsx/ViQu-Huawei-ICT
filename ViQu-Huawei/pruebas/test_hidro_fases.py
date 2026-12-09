"""Red hidrográfica (herramientas/hidrografia.py), fases de la red, clientes privados y acta firmada del COGRID."""
import json

import numpy as np
import pytest

import config as C
from herramientas import hidrografia as H


def _valle():
    """Relieve en V que baja hacia el sur, con un pozo: toda el agua debe salir por el borde sur."""
    f, c = np.mgrid[0:20, 0:21]
    z = 100.0 + (19 - f) * 5 + np.abs(c - 10) * 3
    z[8, 10] -= 30                                           # depresión que el relleno debe vaciar
    return z


def test_relleno_deja_drenar_todo():
    z = _valle()
    mar = np.zeros_like(z, dtype=bool)
    zf = H.rellenar(z, mar)
    assert (zf >= z).all() and zf[8, 10] > z[8, 10]
    destino = H.direcciones(zf, mar, -29.9)
    interiores = np.ones_like(z, dtype=bool)
    interiores[[0, -1], :] = interiores[:, [0, -1]] = False
    assert (destino.reshape(z.shape)[interiores] >= 0).all()  # ninguna celda interior queda sin salida


def test_acumulacion_y_strahler_en_el_valle():
    z = _valle()
    mar = np.zeros_like(z, dtype=bool)
    zf = H.rellenar(z, mar)
    destino = H.direcciones(zf, mar, -29.9)
    acc, orden = H.acumular(zf, destino, 1.0)
    acc2 = acc.reshape(z.shape)
    assert acc2[-1, 10] == acc2.max() > 100                  # el fondo del valle al sur junta casi todo
    so = H.strahler(acc >= 3, destino, orden).reshape(z.shape)
    assert so[-1, 10] >= 2 and so.max() == so[-1, 10]


def test_contorno_de_un_cuadrado():
    m = np.zeros((6, 6), dtype=bool)
    m[1:4, 2:5] = True
    lats = -29.0 - np.arange(6) / 1200
    lons = -71.0 + np.arange(6) / 1200
    anillo = H.contorno(m, lats, lons, tol=1e-9)
    assert anillo[0] == anillo[-1] and len(anillo) <= 6          # esquinas (+ el punto de partida) y cierre
    assert {(round(x, 5), round(y, 5)) for x, y in anillo} >= {(-70.99875, -29.00042), (-70.99625, -29.00292)}


def test_tipo_de_evento_wilford():
    assert H.tipo_evento(0.7, 1.5) == "flujo de detritos"
    assert H.tipo_evento(0.4, 5.0) == "crecida con detritos"
    assert H.tipo_evento(0.1, 50.0) == "crecida"


def test_hidro_calculado_es_coherente():
    if not H.SALIDA.exists():
        pytest.skip("python -m herramientas.hidrografia")
    h = json.loads(H.SALIDA.read_text(encoding="utf-8"))
    nombres = {c["nombre"] for c in h["cuencas"]}
    assert {"Quebrada Santa Gracia", "Quebrada Marquesa"} <= nombres
    for c in h["cuencas"]:
        assert c["area_km2"] > 20 and not c["recortada"] and c["coincidencia_osm"] >= 0.8, c["nombre"]
    assert any(t["rio"] for t in h["cauces"])
    sub = {s["id"]: s for s in h["subcuencas"]}
    assert sub[3]["area_km2"] >= sub[1]["area_km2"]          # la salida junta más que la cabecera


def test_fases_planificadas_y_clientes():
    for f in C.FASES:
        ruta = C.GEO / f"red_{f}.json"
        assert ruta.exists(), f
    r = json.loads((C.GEO / "red_compartida.json").read_text(encoding="utf-8"))
    privados = [s for s in r["sensores"] if s.get("cliente", "publico") != "publico"]
    assert privados and all(s["ilustrativo"] and s["cliente"] in C.CLIENTES for s in privados)
    assert all(c["cubierto"] for q in r["cobertura"].values() for c in q)


def test_cambiar_fase_guarda_y_valida(monkeypatch, tmp_path):
    from simulacion import control
    monkeypatch.setattr(C, "FASE_ARCHIVO", tmp_path / "fase_red.json")
    with pytest.raises(ValueError):
        control.cambiar_fase("galaxia")
    assert control.cambiar_fase("zona")
    assert json.loads((tmp_path / "fase_red.json").read_text(encoding="utf-8"))["fase"] == "zona"
    assert C._fase_guardada() == "zona"


def test_cliente_privado_solo_ve_lo_suyo():
    from comun import usuarios as U
    publico, privado = {"cliente": "publico"}, {"cliente": "privado_a"}
    emp = {"rol": "empresa", "cliente": "privado_a"}
    assert U.ve_sensor(emp, privado) and not U.ve_sensor(emp, publico)
    assert U.ve_sensor({"rol": "cogrid", "cliente": "publico"}, privado)    # el COGRID ve todo
    assert not U.ve_sensor(None, publico)
    assert U.PERMISOS["empresa"] == {"sala"}


def test_acta_firmada_detecta_cambios(monkeypatch, tmp_path):
    from central import protocolo as A
    monkeypatch.setattr(A, "ACTA", tmp_path / "acta.jsonl")
    A.registrar("Informar al encargado comunal", "ROJO", {"nombre": "op1", "rol": "cogrid"})
    A.registrar("Decisión o novedad", "ROJO", {"nombre": "op1", "rol": "cogrid"}, "se envía cuadrilla")
    assert A.verificar_acta()["ok"] and len(A.acta()) == 2
    lineas = A.ACTA.read_text(encoding="utf-8").splitlines()
    lineas[1] = lineas[1].replace("cuadrilla", "nadie")
    A.ACTA.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    assert not A.verificar_acta()["ok"]


def test_reanalisis_no_aplica_el_umbral_fuera_de_rango(monkeypatch):
    """Sin lluvia en ERA5, o con isoterma de día seco, el umbral de Mardones no se evalúa con la isoterma estimada."""
    import pandas as pd

    from herramientas import reanalisis as RA
    t = pd.date_range("2015-03-24", periods=72, freq="h")

    def serie(lluvia_mm, temp_c):
        return lambda *a: (pd.DataFrame({"t": t, "p": lluvia_mm, "temp": temp_c}), 1000.0)

    ev = {"id": 1, "fecha": "2015-03-25", "lugar": "x", "tipo": "flujo", "lat": -30.0, "lon": -70.7}
    monkeypatch.setattr(RA, "_serie", serie(0.0, 25.0))
    seco = RA.evaluar(ev)
    assert not seco["era5_ve_lluvia"] and seco["prob_mardones_era5"] is None
    monkeypatch.setattr(RA, "_serie", serie(1.5, 8.0))          # 36 mm/día, isoterma ≈ 1000 + 8/0,0065 ≈ 2230 m
    lluvia = RA.evaluar(ev)
    assert lluvia["era5_ve_lluvia"] and 2200 <= lluvia["isoterma_estimada_m"] <= 2260
    assert lluvia["prob_mardones_era5"] is not None
