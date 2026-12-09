"""Respaldo satelital del gateway (modelo CEAZA: enlace satelital en los nodos clave, que no depende de las antenas
celulares que caen en un temporal o un apagón).

Caminos del gateway hacia la central:
  1. 4G (principal): la cola completa de tramas (gateway/reenvio.py, almacenar y reenviar).
  2. Satélite Iridium SBD (respaldo): mensajes cortos de hasta 340 bytes (límite de un mensaje SBD saliente). Por ahí
     NO viajan las tramas: van (a) cada cambio de alerta, al instante, y (b) un resumen del estado de cada sensor cada
     15 min. Las tramas completas siguen en la cola y llegan cuando vuelve el 4G.

Formato binario (big-endian), versión 1:
  cabecera   versión(1) | tipo(1: 1 = resumen, 2 = alerta) | timestamp UNIX(4)
  por sensor node_id(1) | estado(1: 0 gris, 1 verde, 2 amarillo, 3 rojo, 4 rojo sin confirmar) | nivel_cm(2, con signo)
             | lluvia ×10 mm/h(2) | batería/20 mV(1)
Con 7 B por sensor caben 47 sensores en un mensaje de 340 B.

Costo, latencia y equipo (módem, antena, plan) se cotizan con el proveedor: config.SATELITE los deja «a cotizar».
"""
from __future__ import annotations

import json
import struct
import threading
import time
from pathlib import Path

import config as C

VERSION = 1
TIPO_RESUMEN, TIPO_ALERTA = 1, 2
ESTADOS = ["GRIS", "VERDE", "AMARILLO", "ROJO", "ROJO_SC"]
_CAB = struct.Struct(">BBI")
_SENSOR = struct.Struct(">BBhHB")


def _sensor_bytes(nid: int, d: dict) -> bytes:
    estado = ESTADOS.index(d.get("estado", "GRIS")) if d.get("estado", "GRIS") in ESTADOS else 0
    nivel = int(max(min(round(d.get("nivel_cm") or 0), 32767), -32768))
    lluvia = int(max(min(round((d.get("lluvia_mm_h") or 0) * 10), 65535), 0))
    bat = int(max(min(round((d.get("bateria_mv") or 0) / 20), 255), 0))
    return _SENSOR.pack(nid, estado, nivel, lluvia, bat)


def codificar(tipo: int, t: float, sensores: dict[int, dict]) -> bytes:
    m = _CAB.pack(VERSION, tipo, int(t)) + b"".join(_sensor_bytes(n, d) for n, d in sorted(sensores.items()))
    if len(m) > C.SATELITE["max_bytes"]:
        raise ValueError(f"mensaje satelital de {len(m)} B > {C.SATELITE['max_bytes']} B")
    return m


def decodificar(m: bytes) -> dict:
    v, tipo, t = _CAB.unpack_from(m)
    if v != VERSION:
        raise ValueError(f"versión {v} desconocida")
    sensores = {}
    for i in range(_CAB.size, len(m), _SENSOR.size):
        nid, e, nivel, lluvia, bat = _SENSOR.unpack_from(m, i)
        sensores[nid] = {"estado": ESTADOS[e] if e < len(ESTADOS) else "GRIS", "nivel_cm": nivel,
                         "lluvia_mm_h": lluvia / 10, "bateria_mv": bat * 20}
    return {"tipo": "resumen" if tipo == TIPO_RESUMEN else "alerta", "t": t, "sensores": sensores, "bytes": len(m)}


class Satelital:
    """Módem Iridium SBD del gateway (simulado): cada mensaje queda en `archivo` (lo que recibiría la central por el
    servicio de Iridium) con su tamaño, para contar mensajes y bytes del plan."""

    def __init__(self, archivo: Path, disponible=lambda: True):
        self.archivo = Path(archivo)
        self.disponible = disponible
        self.lock = threading.Lock()
        self.estado = {"mensajes": 0, "bytes": 0, "ultimo": None, "fallidos": 0}

    def enviar(self, tipo: int, t: float, sensores: dict[int, dict]) -> bool:
        m = codificar(tipo, t, sensores)
        if not self.disponible():
            self.estado["fallidos"] += 1
            return False
        with self.lock:
            self.archivo.parent.mkdir(parents=True, exist_ok=True)
            with self.archivo.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"t_real": time.time(), "hex": m.hex()}) + "\n")
            self.estado["mensajes"] += 1
            self.estado["bytes"] += len(m)
            self.estado["ultimo"] = decodificar(m)
        return True


def recibidos(archivo: Path, ultimos: int = 20) -> list[dict]:
    """Mensajes satelitales que llegaron a la central (los más recientes primero)."""
    try:
        lineas = Path(archivo).read_text(encoding="utf-8").splitlines()[-ultimos:]
    except OSError:
        return []
    out = []
    for ln in reversed(lineas):
        try:
            d = json.loads(ln)
            out.append({**decodificar(bytes.fromhex(d["hex"])), "t_real": d["t_real"]})
        except (ValueError, KeyError, struct.error):
            continue
    return out


def camino(sin_4g: bool, sin_satelite: bool) -> str:
    """Cómo está conectado el gateway con la central."""
    if not sin_4g:
        return "4G"
    return "sin enlace" if sin_satelite else "satélite"
