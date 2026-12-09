"""Radar HLK-LD2413 conectado al PC por un adaptador USB-serie (3,3 V): prueba de banco sin grabar la placa (TRL 4).

Protocolo (manual de usuario V1.0 de Hi-Link, el mismo que implementa firmware/lib/sensores/): 115200 8N1, reporte
continuo de 14 bytes  F4 F3 F2 F1 | 04 00 | distancia (float32 little-endian, mm) | F8 F7 F6 F5,  cada 160 ms.

    python -m herramientas.banco.radar --puerto COM5 --segundos 120 --altura-cm 300
    python -m herramientas.banco.radar --archivo captura.bin          # decodifica una captura cruda

Guarda datos/sitio/radar_<fecha>.csv con: hora UTC, distancia_mm y, si se da la altura de montaje, nivel_cm. Ese CSV se
compara después con la regla limnimétrica (herramientas.banco.contraste).
"""
from __future__ import annotations

import argparse
import csv
import struct
import time
from datetime import datetime, timezone

import config as C

CABECERA = bytes.fromhex("F4F3F2F1")
COLA = bytes.fromhex("F8F7F6F5")
LARGO = 14          # 4 cabecera + 2 largo del dato + 4 distancia + 4 cola


def decodificar(buf: bytes) -> tuple[list[float], bytes]:
    """Distancias en mm de todas las tramas completas de `buf`, y el resto sin procesar (trama incompleta)."""
    out = []
    i = 0
    while True:
        j = buf.find(CABECERA, i)
        if j < 0:
            return out, buf[-3:]                     # puede quedar el inicio de una cabecera cortada
        if len(buf) - j < LARGO:
            return out, buf[j:]
        trama = buf[j:j + LARGO]
        if trama[4:6] == b"\x04\x00" and trama[10:14] == COLA:
            out.append(struct.unpack("<f", trama[6:10])[0])
            i = j + LARGO
        else:
            i = j + 1


def capturar(puerto: str, segundos: float, altura_cm: float | None = None, salida=None) -> list[dict]:
    import serial                                            # pyserial (ya está en el entorno)
    salida = salida or C.SITIO_DIR / f"radar_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.csv"
    salida.parent.mkdir(parents=True, exist_ok=True)
    filas, resto = [], b""
    with serial.Serial(puerto, 115200, timeout=0.2) as s, open(salida, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts_utc", "distancia_mm", "nivel_cm"])
        t_fin = time.time() + segundos
        while time.time() < t_fin:
            dist, resto = decodificar(resto + s.read(256))
            ahora = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
            for d in dist:
                nivel = None if altura_cm is None or d <= 0 else round(altura_cm - d / 10, 1)
                w.writerow([ahora, round(d, 1), nivel])
                filas.append({"ts_utc": ahora, "distancia_mm": d, "nivel_cm": nivel})
    print(f"{len(filas)} lecturas → {salida}")
    if filas:
        import statistics as st
        d = [x["distancia_mm"] for x in filas if x["distancia_mm"] > 0]
        if d:
            print(f"  distancia: mediana {st.median(d):.1f} mm, desviación {st.pstdev(d):.2f} mm, "
                  f"{100 * (len(filas) - len(d)) / len(filas):.1f} % sin eco (0 = umbral sin calibrar, §9.5 del manual)")
    return filas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto")
    ap.add_argument("--archivo", help="captura binaria a decodificar en vez de leer el puerto")
    ap.add_argument("--segundos", type=float, default=60)
    ap.add_argument("--altura-cm", type=float, help="altura de montaje del radar sobre el lecho (cm)")
    a = ap.parse_args()
    if a.archivo:
        dist, _ = decodificar(open(a.archivo, "rb").read())
        print(f"{len(dist)} tramas; primeras: {[round(d, 1) for d in dist[:5]]}")
    elif a.puerto:
        capturar(a.puerto, a.segundos, a.altura_cm)
    else:
        from serial.tools import list_ports
        print("Puertos serie:", [p.device for p in list_ports.comports()] or "ninguno")


if __name__ == "__main__":
    main()
