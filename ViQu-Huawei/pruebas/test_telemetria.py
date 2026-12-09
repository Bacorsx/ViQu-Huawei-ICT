"""Trama de 24 B: especificación Python y compatibilidad firmware C++ ↔ gateway Python (docs/TRAMA.md)."""
import struct
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comun import telemetria as T  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
CLAVE = T.derivar_clave_nodo(bytes(range(16)), 1)
LECTURA = T.Lectura(1, 42, 1789732800, 4012, 224, 1.4, 31.5, T.FLAG_MODO_RAPIDO | T.FLAG_VIB_AMARILLO)
# vector de referencia (docs/TRAMA.md, ejemplo): lo genera también firmware/pruebas/prueba_telemetria.cpp
VECTOR = "0001" "0000002a" "6aad27c0" "0fac" "00e0" "000e" "013b" "0048"


def test_ida_y_vuelta():
    msg = T.codificar(LECTURA, CLAVE)
    assert len(msg) == T.LARGO_MENSAJE == 24 and T.LARGO_CUERPO == 20
    assert msg[:20].hex() == VECTOR
    l = T.decodificar(msg, CLAVE)
    assert (l.node_id, l.seq, l.timestamp, l.bateria_mv, l.distancia_cm, l.lluvia_mm, l.humedad_pct) == \
           (1, 42, 1789732800, 4012, 224, 1.4, 31.5)
    assert l.vib_nivel == 1 and "vib_amarillo" in l.a_dict()["flags_txt"]


def test_campos_sin_dato_y_repetidor():
    clave2 = T.derivar_clave_nodo(bytes(range(16)), 2)
    lat = T.Lectura(2, 7, 1789732800, 3300, T.SIN_ECO, 0, None, T.FLAG_REPETIDOR | T.FLAG_REINICIO)
    l = T.decodificar(T.codificar(lat, clave2), clave2)
    assert l.es_repetidor and l.humedad_pct is None and l.distancia_cm == T.SIN_ECO and l.vib_nivel == 0


def test_tamano_en_el_aire():
    # 24 B caben en un solo bloque AES de 32 B: el paquete Reticulum es el mismo que con 20 B o 31 B
    assert T.bytes_reticulum(24) == T.bytes_reticulum(20) == T.bytes_reticulum(31) == 131
    assert T.bytes_reticulum(24, via_transporte=True) == 147


@pytest.mark.parametrize("pos", range(24))
def test_rechaza_cualquier_byte_alterado(pos):
    alterado = bytearray(T.codificar(LECTURA, CLAVE)); alterado[pos] ^= 0x01
    with pytest.raises(T.MensajeInvalido):
        T.decodificar(bytes(alterado), CLAVE)


def test_rechaza_otra_clave_y_otro_largo():
    msg = T.codificar(LECTURA, CLAVE)
    with pytest.raises(T.MensajeInvalido):
        T.decodificar(msg, T.derivar_clave_nodo(bytes(range(16)), 3))
    with pytest.raises(T.MensajeInvalido):
        T.decodificar(msg + b"\x00", CLAVE)


def test_rechaza_flags_reservados():
    for bit in (14, 15):
        l = T.Lectura(1, 1, 1789732800, 3300, 100, 0, 10, 1 << bit)
        with pytest.raises(T.MensajeInvalido):
            T.decodificar(T.codificar(l, CLAVE), CLAVE)


def test_hora_vieja_se_acepta_y_se_nombra():
    """Bit 13 (firmware con GPS): la hora no se confirma hace > 48 h. Las tramas antiguas (sin el bit) no cambian."""
    l = T.Lectura(1, 1, 1789732800, 3300, 100, 0, 10, T.FLAG_HORA_VIEJA)
    d = T.decodificar(T.codificar(l, CLAVE), CLAVE)
    assert d.flags == T.FLAG_HORA_VIEJA and T.NOMBRES_FLAGS[T.FLAG_HORA_VIEJA] == "hora_vieja"


def test_topes_de_codificacion():
    l = T.Lectura(1, 2**32 + 5, 1789732800, 3300, 70000, 9000.0, 150.0, 0)
    m = T.codificar(l, CLAVE)
    seq, _, _, dist, llu, hum, _ = struct.unpack(">IIHHHHH", m[2:20])
    assert seq == 5 and dist == T.SIN_ECO and llu == 0xFFFE and hum == 1000


def test_vector_cruzado():
    """Requiere el firmware para PC compilado (cmake); se omite si no existe."""
    exe = RAIZ / "firmware/build/prueba_telemetria"
    if not exe.exists() and not exe.with_suffix(".exe").exists():
        pytest.skip("sin firmware/build/prueba_telemetria")
    try:
        salida = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    except OSError:      # compilado en WSL (Linux): desde Windows no se puede ejecutar
        pytest.skip("prueba_telemetria es de Linux: correr esta prueba dentro de WSL")
    clave_hex, msg_hex, ok = salida.split()
    assert CLAVE.hex() == clave_hex and ok == "OK"
    assert T.codificar(LECTURA, CLAVE).hex() == msg_hex


def test_tramas_criticas_piden_prueba_de_entrega():
    def trama(flags):
        return T.codificar(T.Lectura(1, 1, 1789732800, 3300, 200, 0, 10, flags), CLAVE)
    assert T.es_critica(trama(T.FLAG_TRIP_WIRE)) and T.es_critica(trama(T.FLAG_VIB_ROJO | T.FLAG_MODO_RAPIDO))
    assert not T.es_critica(trama(T.FLAG_VIB_AMARILLO | T.FLAG_MODO_RAPIDO)) and not T.es_critica(trama(0))
    assert not T.es_critica(trama(T.FLAG_TRIP_WIRE)[:20])          # largo inválido


def test_desglose_del_vector_de_referencia():
    d = T.desglose(T.codificar(LECTURA, CLAVE), CLAVE)
    campos = {f["campo"]: f for f in d["campos"]}
    assert sum(f["largo"] for f in d["campos"]) == 24
    assert campos["seq"]["hex"] == "00 00 00 2a" and campos["bateria"]["valor"] == "4012"
    assert campos["humedad"]["valor"] == "31.5" and campos["mac"]["valor"] == "0a1a7a4d"
    assert [f["nombre"] for f in d["flags"]] == ["modo_rapido", "vib_amarillo"] and d["mac_ok"] is True
    assert T.desglose(T.codificar(LECTURA, CLAVE), T.derivar_clave_nodo(bytes(16), 1))["mac_ok"] is False
