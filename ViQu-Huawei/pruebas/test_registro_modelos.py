"""Registro auditable del modelo: versiones, puerta de regresión, cadena firmada, integridad y vuelta atrás."""
import json

import pandas as pd
import pytest

import config as C
from central import registro_modelos as RM


def _meta(precision: float, deteccion: float = 0.8, entrenado: str = "2027-01-01T00:00:00+00:00") -> dict:
    return {"entrenado": entrenado, "huella_datos": {"lluvia_horaria": {"filas": 1}},
            "metricas": {f"{m}min": {"alerta_rojo": {"modelo": {"precision": precision, "deteccion_POD": deteccion,
                                                                "pr_auc": 0.6}},
                                     "modelo_eventos": {"NSE": 0.8}} for m in C.HORIZONTES_MIN}}


@pytest.fixture
def modelos(tmp_path, monkeypatch):
    """datos/modelos aislado, con una versión «vigente» de archivos falsos."""
    monkeypatch.setattr(C, "MODELOS", tmp_path)
    monkeypatch.setattr(RM, "huella_config", lambda: "cfg")
    monkeypatch.setattr(RM, "TABLAS", [])                          # las pruebas no tocan la base
    for a in RM.ARCHIVOS[1:]:
        (tmp_path / a).write_bytes(b"modelo viejo " + a.encode())
    (tmp_path / "metricas.json").write_text(json.dumps(_meta(0.92)), encoding="utf-8")
    RM.asegurar_inicial()
    return tmp_path


def _staging(base, meta, contenido=b"modelo nuevo "):
    st = base / "_entrenando"
    st.mkdir(exist_ok=True)
    for a in RM.ARCHIVOS[1:]:
        (st / a).write_bytes(contenido + a.encode())
    (st / "metricas.json").write_text(json.dumps(meta), encoding="utf-8")
    return st


def _hist():
    return pd.DataFrame({"horizonte_min": [15], "node_id": [1], "ts": [pd.Timestamp("2027-01-01")], "nivel_pred_cm": [3.0]})


def test_version_inicial_queda_vigente_y_firmada(modelos):
    vs = RM.versiones()
    assert len(vs) == 1 and vs[0]["estado"] == "vigente" and RM.vigente_id() == vs[0]["id"]
    assert RM.verificar()["ok"]
    assert RM.bitacora()[0]["evento"] == "version_inicial"


def test_version_que_empeora_queda_candidata(modelos):
    st = _staging(modelos, _meta(0.85, entrenado="2027-02-01T00:00:00+00:00"))   # precisión 92 % → 85 %
    r = RM.registrar_entrenamiento(st, _meta(0.85, entrenado="2027-02-01T00:00:00+00:00"),
                                   {"gold_predicciones_hist": _hist()})
    assert not r["promovida"] and any("precision" in x for x in r["regresiones"])
    assert (modelos / "modelo_15min.pkl").read_bytes().startswith(b"modelo viejo")          # lo vigente no cambió
    assert [b["evento"] for b in RM.bitacora()][-2:] == ["entrenamiento", "retenida"]


def test_version_sin_regresion_se_promueve_y_se_puede_volver_atras(modelos):
    primera = RM.vigente_id()
    meta = _meta(0.93, entrenado="2027-03-01T00:00:00+00:00")
    r = RM.registrar_entrenamiento(_staging(modelos, meta), meta, {"gold_predicciones_hist": _hist()})
    assert r["promovida"] and RM.vigente_id() == r["id"]
    assert (modelos / "modelo_15min.pkl").read_bytes().startswith(b"modelo nuevo")
    assert {m["id"]: m["estado"] for m in RM.versiones()}[primera] == "retirada"
    RM.poner_vigente(primera, "vuelta atrás de prueba")
    assert RM.vigente_id() == primera and (modelos / "modelo_15min.pkl").read_bytes().startswith(b"modelo viejo")
    assert RM.verificar()["ok"]


def test_forzar_promueve_aunque_empeore_y_queda_registrado(modelos):
    meta = _meta(0.80, entrenado="2027-04-01T00:00:00+00:00")
    r = RM.registrar_entrenamiento(_staging(modelos, meta), meta, {"gold_predicciones_hist": _hist()}, forzar=True)
    assert r["promovida"] and r["regresiones"]
    assert RM.bitacora()[-1]["forzada"] is True


def test_detecta_bitacora_o_archivo_alterado(modelos):
    vid = RM.vigente_id()
    (modelos / "versiones" / vid / "modelo_15min.pkl").write_bytes(b"manipulado")
    r = RM.verificar()
    assert not r["ok"] and f"{vid}/modelo_15min.pkl" in r["archivos_alterados"]
    with pytest.raises(RuntimeError):
        RM.poner_vigente(vid, "no debe usar una versión alterada")


def test_bitacora_editada_rompe_la_cadena(modelos):
    p = modelos / "registro.jsonl"
    lineas = p.read_text(encoding="utf-8").splitlines()
    reg = json.loads(lineas[0])
    reg["version"] = "otra"
    p.write_text(json.dumps(reg) + "\n", encoding="utf-8")
    assert not RM.verificar()["cadena"]["ok"]


def test_huella_de_predicciones_estable_al_reordenar():
    h = pd.DataFrame({"horizonte_min": [15, 30], "node_id": [1, 3], "ts": pd.to_datetime(["2027-01-01", "2027-01-02"]),
                      "nivel_pred_cm": [1.004, 2.0]})
    assert RM.huella_predicciones(h) == RM.huella_predicciones(h.iloc[::-1].assign(nivel_pred_cm=[2.0, 1.0041]))
