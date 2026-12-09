"""Entrada de datos a la base de la central (central/carga.py, central/sql/010_base.sql). Usa la base de prueba."""
import json

import pytest

import config as C
from central import carga
from comun import almacen as A
from comun import auditoria
from comun import telemetria as T

pytestmark = pytest.mark.skipif(not A.disponible(), reason="sin PostgreSQL de prueba (credenciales.json → postgres.url_prueba)")


def _registros(seqs, nodo=1):
    clave = T.derivar_clave_nodo(bytes.fromhex(C.CLAVE_MAESTRA_HEX), nodo)
    out = []
    for s in seqs:
        l = T.Lectura(nodo, s, 1789732800 + 300 * s, 3300, 200, 0.2, 12.0, 0)
        out.append({**l.a_dict(), "rx_epoch": 1789732802 + 300 * s, "payload_hex": T.codificar(l, clave).hex(),
                    "rssi_dbm": -101.0, "snr_db": 6.5, "saltos": 2, "via_node": 2, "latencia_s": 2.0, "proc_ms": 0.1,
                    "bytes_aire": 147})
    return out


def test_migra_y_carga_idempotente():
    carga.preparar_base()
    carga.vaciar_simulacion()
    assert carga.cargar_registros(_registros(range(0, 5))) == 5
    assert carga.cargar_registros(_registros(range(3, 8))) == 3          # lote reenviado con 2 tramas repetidas
    b = carga.leer_bronze()
    assert len(b) == 8 and set(b["seq"]) == set(range(8))
    assert {"timestamp", "rx_epoch", "distancia_cm", "flags_txt", "vib_nivel"} <= set(b.columns)
    assert len(A.filas("SELECT * FROM nodo")) == len(C.NODOS) + 1


def test_alertas_solo_con_cadena_valida(tmp_path):
    carga.preparar_base()
    ruta = tmp_path / "alertas.jsonl"
    reg = auditoria.RegistroFirmado(ruta)
    for i in range(3):
        reg.agregar({"node_id": 3, "timestamp": 1789732800 + 60 * i, "estado": "ROJO", "cambio": "VERDE→ROJO",
                     "confirmado": True, "mensaje": f"prueba {i}"})
    assert carga.cargar_alertas(ruta, gateway="GWPRUEBA") == 3
    assert carga.cargar_alertas(ruta, gateway="GWPRUEBA") == 0           # idempotente
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    alterada = json.loads(lineas[1]); alterada["estado"] = "VERDE"
    ruta.write_text("\n".join([lineas[0], json.dumps(alterada), lineas[2]]), encoding="utf-8")
    with pytest.raises(ValueError):                                     # un registro alterado no entra a la central
        carga.cargar_alertas(ruta, gateway="GWPRUEBA2")


def test_api_recibe_lotes_del_gateway():
    from fastapi import HTTPException
    from central.api import recibir_lote                                # el endpoint POST /central/bronze
    carga.preparar_base()
    carga.vaciar_simulacion()
    lote = {"gateway": "GW01", "registros": _registros(range(10, 14), nodo=3)}
    r = recibir_lote(lote)
    assert {k: r[k] for k in ("aceptados", "nuevos", "rechazados")} == {"aceptados": 4, "nuevos": 4, "rechazados": 0}
    assert "isoterma" in r                                              # bajada al gateway (None sin pronóstico)
    assert recibir_lote(lote)["nuevos"] == 0                            # reenviado: no duplica
    with pytest.raises(HTTPException):
        recibir_lote({"gateway": "GW 01", "registros": []})
