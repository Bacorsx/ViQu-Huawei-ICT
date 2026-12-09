"""Trama de telemetría del nodo (24 B, big-endian). Especificación de referencia.

Debe coincidir byte a byte con firmware/lib/telemetria/Telemetria.cpp
(prueba: firmware/build/prueba_telemetria y pruebas/test_telemetria.py). Diccionario completo: docs/TRAMA.md.

  off  largo  campo       codificación
   0     2    node_id     entero sin signo
   2     4    seq         contador monotónico (anti-repetición; persiste entre reinicios)
   6     4    timestamp   segundos UNIX (UTC)
  10     2    bateria     mV
  12     2    distancia   cm del sensor al agua; 0xFFFF = sin eco
  14     2    lluvia      décimas de mm desde la lectura anterior
  16     2    humedad     décimas de %; 0xFFFF = sin sensor
  18     2    flags       ver FLAG_*
  20     4    mac         HMAC-SHA256(K_nodo, bytes 0..19)[:4]
  K_nodo = HMAC-SHA256(K_maestra, "edgeiot-nodo" ‖ node_id)[:16]

Es la trama del informe (§3.1) con el contador anti-repetición que pide el diagnóstico y un MAC por nodo en lugar
del CRC. Reticulum ya cifra el paquete hacia el gateway (X25519 + AES + HMAC), pero un paquete a un destino SINGLE no
identifica al emisor: el MAC por nodo es lo que permite rechazar tramas falsificadas, y el `seq`, las repetidas.
"""
from __future__ import annotations

import hashlib
import hmac
import struct
from dataclasses import dataclass, asdict

FMT = ">HIIHHHHH"
LARGO_CUERPO = struct.calcsize(FMT)      # 20
LARGO_MAC = 4
LARGO_MENSAJE = LARGO_CUERPO + LARGO_MAC  # 24
SIN_ECO = 0xFFFF
SIN_DATO = 0xFFFF

FLAG_BATERIA_BAJA = 1 << 0
FLAG_FALLA_NIVEL = 1 << 1       # ni el radar ni el JSN-SR04T dieron una distancia válida
FLAG_TRIP_WIRE = 1 << 2         # cable de ruptura cortado
FLAG_MODO_RAPIDO = 1 << 3       # transmisión adaptativa activa
FLAG_LLUVIA_SATURADA = 1 << 4
FLAG_SIN_HORA = 1 << 5          # RTC sin sincronizar: el gateway usa la hora de llegada
FLAG_VIB_AMARILLO = 1 << 6      # geófono sobre el umbral amarillo
FLAG_VIB_ROJO = 1 << 7          # geófono sobre el umbral rojo
FLAG_NIVEL_RESPALDO = 1 << 8    # radar sin eco: distancia del JSN-SR04T compensado
FLAG_SIN_TEMP = 1 << 9          # DS18B20 sin lectura: JSN-SR04T compensado con 20 °C
FLAG_REINICIO = 1 << 10         # primera trama tras un arranque en frío
FLAG_DESPERTAR_EXT = 1 << 11    # despertó fuera de ciclo (EXT_INT de la powerTimer)
FLAG_REPETIDOR = 1 << 12        # latido de un repetidor
FLAG_HORA_VIEJA = 1 << 13       # hora del RTC sin confirmar con GPS hace > 48 h (puede haber derivado)
FLAGS_RESERVADOS = 0xC000       # bits 14–15: deben ir en 0
NOMBRES_FLAGS = {FLAG_BATERIA_BAJA: "bateria_baja", FLAG_FALLA_NIVEL: "falla_sensor", FLAG_TRIP_WIRE: "trip_wire",
                 FLAG_MODO_RAPIDO: "modo_rapido", FLAG_LLUVIA_SATURADA: "lluvia_saturada", FLAG_SIN_HORA: "sin_hora",
                 FLAG_VIB_AMARILLO: "vib_amarillo", FLAG_VIB_ROJO: "vib_rojo", FLAG_NIVEL_RESPALDO: "nivel_respaldo",
                 FLAG_SIN_TEMP: "sin_temp", FLAG_REINICIO: "reinicio", FLAG_DESPERTAR_EXT: "despertar_ext",
                 FLAG_REPETIDOR: "repetidor", FLAG_HORA_VIEJA: "hora_vieja"}


class MensajeInvalido(ValueError):
    pass


@dataclass
class Lectura:
    node_id: int
    seq: int
    timestamp: int
    bateria_mv: int
    distancia_cm: int
    lluvia_mm: float
    humedad_pct: float | None
    flags: int

    @property
    def vib_nivel(self) -> int:
        """0 = normal, 1 = geófono sobre el umbral amarillo, 2 = sobre el rojo."""
        return 2 if self.flags & FLAG_VIB_ROJO else 1 if self.flags & FLAG_VIB_AMARILLO else 0

    @property
    def es_repetidor(self) -> bool:
        return bool(self.flags & FLAG_REPETIDOR)

    def a_dict(self) -> dict:
        d = asdict(self)
        d["vib_nivel"] = self.vib_nivel
        d["flags_txt"] = ",".join(n for b, n in NOMBRES_FLAGS.items() if self.flags & b)
        return d


def derivar_clave_nodo(maestra: bytes, node_id: int) -> bytes:
    return hmac.new(maestra, b"edgeiot-nodo" + struct.pack(">H", node_id), hashlib.sha256).digest()[:16]


def _u16(v: float, escala: float, tope: int) -> int:
    return min(max(int(v * escala + 0.5), 0), tope)


def codificar(l: Lectura, clave_nodo: bytes) -> bytes:
    hum = SIN_DATO if l.humedad_pct is None or l.humedad_pct < 0 else _u16(l.humedad_pct, 10, 1000)
    cuerpo = struct.pack(FMT, l.node_id, l.seq & 0xFFFFFFFF, l.timestamp, _u16(l.bateria_mv, 1, 0xFFFF),
                         min(l.distancia_cm, SIN_ECO), _u16(l.lluvia_mm, 10, 0xFFFE), hum, l.flags & 0xFFFF)
    return cuerpo + hmac.new(clave_nodo, cuerpo, hashlib.sha256).digest()[:LARGO_MAC]


def es_critica(msg: bytes) -> bool:
    """Trama que el nodo envía con prueba de entrega y reintentos: cable cortado o geófono sobre el umbral rojo."""
    return len(msg) == LARGO_MENSAJE and bool(struct.unpack(">H", msg[18:20])[0] & (FLAG_TRIP_WIRE | FLAG_VIB_ROJO))


def node_id_de(msg: bytes) -> int:
    if len(msg) != LARGO_MENSAJE:
        raise MensajeInvalido(f"largo {len(msg)} B (se esperan {LARGO_MENSAJE})")
    return struct.unpack(">H", msg[:2])[0]


def decodificar(msg: bytes, clave_nodo: bytes) -> Lectura:
    node_id_de(msg)
    cuerpo, mac = msg[:LARGO_CUERPO], msg[LARGO_CUERPO:]
    if not hmac.compare_digest(hmac.new(clave_nodo, cuerpo, hashlib.sha256).digest()[:LARGO_MAC], mac):
        raise MensajeInvalido("MAC inválido: trama falsificada, alterada o de un nodo no registrado")
    nid, seq, ts, bat, dist, llu, hum, flg = struct.unpack(FMT, cuerpo)
    if flg & FLAGS_RESERVADOS:
        raise MensajeInvalido(f"flags reservados en uso (0x{flg:04x}): firmware de otra versión")
    return Lectura(nid, seq, ts, bat, dist, llu / 10, None if hum == SIN_DATO else hum / 10, flg)


# ---------------------------------------------------------------------------
# Tamaño en el aire con Reticulum (para el modelo de red y el simulador por lotes)
# ---------------------------------------------------------------------------
def bytes_reticulum(payload: int = LARGO_MENSAJE, via_transporte: bool = False) -> int:
    """Paquete DATA a destino SINGLE: cabecera 19 B (35 B con transport_id) + token cifrado
    (clave efímera 32 B + IV 16 B + texto cifrado con relleno PKCS7 + HMAC 32 B)."""
    cifrado = (payload // 16 + 1) * 16
    return (35 if via_transporte else 19) + 32 + 16 + cifrado + 32


# ---------------------------------------------------------------------------
# Desglose byte a byte (manual de la trama en el panel, docs/TRAMA.md §2)
# ---------------------------------------------------------------------------
CAMPOS = [  # (nombre, offset, largo, unidad, descripción)
    ("node_id", 0, 2, "", "identificador del nodo"),
    ("seq", 2, 4, "", "contador monotónico (anti-repetición)"),
    ("timestamp", 6, 4, "s UNIX (UTC)", "hora del RTC al medir"),
    ("bateria", 10, 2, "mV", "tensión de la batería"),
    ("distancia", 12, 2, "cm", "del sensor al agua; 0xFFFF = sin eco"),
    ("lluvia", 14, 2, "0,1 mm", "lluvia desde la trama anterior"),
    ("humedad", 16, 2, "0,1 %", "humedad del suelo; 0xFFFF = sin sensor"),
    ("flags", 18, 2, "bits", "banderas (sección 3 del manual)"),
    ("mac", 20, 4, "", "HMAC-SHA256(K_nodo, bytes 0..19)[:4]"),
]


def desglose(msg: bytes, clave_nodo: bytes | None = None) -> dict:
    """Campos de una trama con su offset, bytes en hex, valor crudo e interpretado; flags activas y MAC verificado."""
    if len(msg) != LARGO_MENSAJE:
        raise MensajeInvalido(f"largo {len(msg)} B (se esperan {LARGO_MENSAJE})")
    filas = []
    for nombre, off, n, unidad, desc in CAMPOS:
        b = msg[off:off + n]
        crudo = int.from_bytes(b, "big")
        if nombre == "timestamp":
            from datetime import datetime, timezone
            valor = datetime.fromtimestamp(crudo, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        elif nombre in ("lluvia", "humedad"):
            valor = "sin dato" if crudo == SIN_DATO and nombre == "humedad" else f"{crudo / 10:.1f}"
        elif nombre == "distancia":
            valor = "sin eco" if crudo == SIN_ECO else str(crudo)
        elif nombre == "flags":
            valor = f"0x{crudo:04x}"
        elif nombre == "mac":
            valor = b.hex()
        else:
            valor = str(crudo)
        filas.append({"campo": nombre, "offset": off, "largo": n, "hex": b.hex(" "), "crudo": crudo, "valor": valor,
                      "unidad": unidad, "descripcion": desc})
    flags = int.from_bytes(msg[18:20], "big")
    activas = [{"bit": b.bit_length() - 1, "mascara": f"0x{b:04x}", "nombre": n} for b, n in NOMBRES_FLAGS.items() if flags & b]
    mac_ok = None
    if clave_nodo is not None:
        mac_ok = hmac.compare_digest(hmac.new(clave_nodo, msg[:LARGO_CUERPO], hashlib.sha256).digest()[:LARGO_MAC],
                                     msg[LARGO_CUERPO:])
    return {"campos": filas, "flags": activas, "reservados": bool(flags & FLAGS_RESERVADOS), "mac_ok": mac_ok}
