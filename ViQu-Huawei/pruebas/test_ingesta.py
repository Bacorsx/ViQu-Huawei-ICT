"""Ingesta del gateway: MAC, seq monotónico persistido, tramas desordenadas, repeticiones y hora (gateway/ingesta.py)."""
import config as C
from comun import telemetria as T
from gateway.ingesta import Ingesta, VENTANA_SEQ, FRESCURA_S

CLAVE = T.derivar_clave_nodo(bytes.fromhex(C.CLAVE_MAESTRA_HEX), 1)
T0 = 1789732800


def trama(seq, ts=None, flags=0):
    return T.codificar(T.Lectura(1, seq, T0 + 300 * seq if ts is None else ts, 3300, 200, 0, 10, flags), CLAVE)


def meta(seq=0, rx=None):
    return {"rx_epoch": T0 + 300 * seq + 2 if rx is None else rx, "rssi_dbm": -100, "snr_db": 5, "saltos": 2, "bytes_aire": 147}


def test_acepta_en_orden_y_descarta_la_copia_de_la_malla(tmp_path):
    ing = Ingesta(archivo_seq=tmp_path / "seq.json")
    assert ing.procesar(trama(1), meta(1))[0] is not None
    reg, rech = ing.procesar(trama(1), meta(1))
    assert reg is None and rech["duplicado"]


def test_rechaza_la_repeticion_de_una_trama_vieja(tmp_path):
    ing = Ingesta(archivo_seq=tmp_path / "seq.json")
    for s in range(1, 400):
        ing.procesar(trama(s), meta(s))
    reg, rech = ing.procesar(trama(10), meta(400))                     # capturada antes y reinyectada ahora
    assert ing.procesar(trama(398), meta(400))[1]["duplicado"]          # reciente: es una copia de la malla
    assert reg is None and "repetición" in rech["motivo"] and not rech.get("duplicado")


def test_acepta_una_trama_desordenada_reciente(tmp_path):
    ing = Ingesta(archivo_seq=tmp_path / "seq.json")
    ing.procesar(trama(5), meta(5))
    ing.procesar(trama(7), meta(7))
    assert ing.procesar(trama(6), meta(7))[0] is not None                # llegó después por otra ruta
    vieja = trama(4, ts=T0)                                              # dentro de la ventana pero medida hace horas
    assert ing.procesar(vieja, meta(rx=T0 + FRESCURA_S + 600))[0] is None
    assert VENTANA_SEQ >= 16


def test_el_seq_sobrevive_al_reinicio_del_gateway(tmp_path):
    ing = Ingesta(archivo_seq=tmp_path / "seq.json")
    for s in range(100, 200):
        ing.procesar(trama(s), meta(s))
    ing.guardar()
    otra = Ingesta(archivo_seq=tmp_path / "seq.json")                   # el gateway se reinició
    assert otra.ultimo[1] == 199
    assert otra.procesar(trama(20), meta(201))[0] is None                # no acepta una trama vieja reinyectada
    assert otra.procesar(trama(215, flags=T.FLAG_REINICIO), meta(215))[0] is not None   # el nodo saltó a su reserva
    otra.reiniciar_nodo(1)                                               # nodo reaprovisionado: empieza de nuevo
    assert otra.procesar(trama(0), meta(0))[0] is not None


def test_rechaza_hora_del_futuro(tmp_path):
    ing = Ingesta(archivo_seq=tmp_path / "seq.json")
    reg, rech = ing.procesar(trama(1, ts=T0 + 7200), meta(rx=T0))
    assert reg is None and "futuro" in rech["motivo"]
    assert ing.procesar(trama(2, ts=T0 + 7200, flags=T.FLAG_SIN_HORA), meta(rx=T0))[0] is not None   # sin hora: se usa la de llegada


def test_simulacion_sin_archivo_no_persiste():
    ing = Ingesta(archivo_seq=None)
    assert ing.procesar(trama(0), meta(0))[0] is not None
    ing.guardar()                                                        # no escribe nada
