"""Controles normativos (docs/NORMATIVA.md): potencia SUBTEL, registro de alertas firmado y encuadre de apoyo a la decisión."""
import json

import config as C
from comun import auditoria as A
from gateway.capa_critica import mensaje_operador


def test_configuracion_de_radio_cumple_subtel():
    assert C.verificar_potencia() == []
    assert C.pire_dbm() <= C.NORMA_RADIO["pire_max_dbm"]


def test_detecta_potencia_y_antena_fuera_de_norma():
    assert any("p.i.r.e." in f for f in C.verificar_potencia({**C.LORA, "potencia_dbm": 22, "ganancia_antena_dbi": 6}))
    assert any("dBi" in f for f in C.verificar_potencia({**C.LORA, "ganancia_antena_dbi": 8}))
    assert any("frecuencia" in f for f in C.verificar_potencia({**C.LORA, "frecuencia_mhz": 902.0}))


def test_registro_encadenado_detecta_alteracion_borrado_y_reorden(tmp_path):
    ruta = tmp_path / "alertas.jsonl"
    reg = A.RegistroFirmado(ruta)
    for i in range(4):
        reg.agregar({"node_id": 1, "estado": "ROJO" if i % 2 else "AMARILLO", "i": i})
    assert A.verificar(ruta) == {"ok": True, "lineas": 4, "error": None}
    assert A.RegistroFirmado(ruta).ultimo == reg.ultimo            # retoma la cadena al reabrir

    lineas = ruta.read_text(encoding="utf-8").splitlines()
    alterada = json.loads(lineas[1]); alterada["estado"] = "VERDE"
    (tmp_path / "a.jsonl").write_text("\n".join([lineas[0], json.dumps(alterada)] + lineas[2:]), encoding="utf-8")
    assert "alterado" in A.verificar(tmp_path / "a.jsonl")["error"]
    (tmp_path / "b.jsonl").write_text("\n".join([lineas[0]] + lineas[2:]), encoding="utf-8")
    assert "cadena" in A.verificar(tmp_path / "b.jsonl")["error"]
    (tmp_path / "c.jsonl").write_text("\n".join([lineas[1], lineas[0]] + lineas[2:]), encoding="utf-8")
    assert not A.verificar(tmp_path / "c.jsonl")["ok"]


def test_registro_no_se_puede_rehacer_sin_la_clave(tmp_path):
    ruta = tmp_path / "alertas.jsonl"
    A.RegistroFirmado(ruta, clave=b"otra clave").agregar({"estado": "ROJO"})
    assert not A.verificar(ruta)["ok"]                               # firmado con otra clave: no verifica


def test_mensaje_al_operador_sugiere_protocolo_y_no_ordena_evacuar():
    res = {"estado": "ROJO", "node_id": 1, "nivel_kf": 95.0, "subida_15min": 30.0, "vib_nivel": 2}
    m = mensaje_operador(res, "Quebrada A")
    assert "COGRID" in m and "Plan Comunal de Emergencia" in m and "evacu" not in m.lower()
    assert "→" not in mensaje_operador({**res, "estado": "VERDE"}, "Quebrada A")
