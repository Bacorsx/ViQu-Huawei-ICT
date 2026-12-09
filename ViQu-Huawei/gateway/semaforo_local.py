"""Semáforo físico en el gateway (falencia E4 / A4: «la autoridad ve el estado aunque caiga la central»; evaluación externa, P14).

Una torre de LED de 12 V (verde, amarillo, rojo) conectada a la Orange Pi AIpro por un módulo de 3 relés o MOSFET, que
muestra el PEOR estado de la capa crítica. En la maqueta es lo que el jurado ve cambiar. Parpadea en rojo sin confirmar
y en pérdida de señal (lo hace el hilo del gateway: aquí solo se fija el estado de cada línea).

Configuración por entorno (no hace falta tocar el código):
  VIQU_SEMAFORO=gpiod:gpiochip1:verde=5,amarillo=6,rojo=13     líneas GPIO con libgpiod (comando gpioset)
  VIQU_SEMAFORO=serial:COM5   (o serial:/dev/ttyUSB0)           envía el estado por USB a una placa barata (ESP32 o
                                                                BearPi) que enciende los LED: el gateway en un notebook,
                                                                sin GPIO (firmware/semaforo_serial/semaforo_serial.ino)
  VIQU_SEMAFORO=consola                                         imprime el estado (pruebas, sin hardware)
  sin la variable                                               no hace nada
Las líneas exactas dependen de la placa: ver el pinout de la Orange Pi AIpro (docs/PROTOTIPO_Y_MAQUETA.md §4).
"""
from __future__ import annotations

import os
import subprocess

from comun.reglas import ORDEN

COLORES = ("verde", "amarillo", "rojo")


def luces(estado: str) -> dict[str, bool]:
    """Qué luces van encendidas para un estado: GRIS = ninguna (sin dato confiable), ROJO_SC = rojo (parpadeo aparte)."""
    e = "ROJO" if estado in ("ROJO", "ROJO_SC") else estado
    return {c: c.upper() == e for c in COLORES}


def peor_estado(capa) -> str:
    estados = [st.estado for st in capa.sensores.values()] or ["GRIS"]
    return max(estados, key=lambda s: ORDEN.get(s, -1))


class Semaforo:
    def __init__(self, especificacion: str | None = None):
        esp = especificacion if especificacion is not None else os.environ.get("VIQU_SEMAFORO", "")
        self.tipo, self.chip, self.lineas, self.ultimo = "ninguno", None, {}, None
        self.puerto = None
        if esp == "consola":
            self.tipo = "consola"
        elif esp.startswith("serial:"):
            self.tipo, self.chip = "serial", esp.split(":", 1)[1]
        elif esp.startswith("gpiod:"):
            _, self.chip, pares = esp.split(":", 2)
            self.lineas = {k: int(v) for k, v in (p.split("=") for p in pares.split(","))}
            self.tipo = "gpiod"

    def mostrar(self, estado: str) -> dict[str, bool] | None:
        """Enciende las luces del estado si cambió. Devuelve las luces fijadas (o None si no cambió)."""
        if self.tipo == "ninguno" or estado == self.ultimo:
            return None
        self.ultimo = estado
        l = luces(estado)
        if self.tipo == "consola":
            print(f"[semáforo] {estado}: " + " ".join(f"{c}={'ON' if v else 'off'}" for c, v in l.items()))
        elif self.tipo == "serial":
            # una línea por cambio: «VERDE», «AMARILLO», «ROJO», «ROJO_SC» o «GRIS» (la placa decide el parpadeo)
            try:
                if self.puerto is None:
                    import serial                                 # pyserial (dependencia de Reticulum)
                    self.puerto = serial.Serial(self.chip, 115200, timeout=0.2, write_timeout=0.5)
                self.puerto.write(f"{estado}\n".encode())
            except Exception:                                     # noqa: BLE001 — el semáforo nunca frena la capa crítica
                self.puerto = None                                # se reintenta con el próximo cambio
                self.ultimo = None
        elif self.tipo == "gpiod":
            args = [f"{self.lineas[c]}={1 if l[c] else 0}" for c in COLORES if c in self.lineas]
            try:
                subprocess.run(["gpioset", self.chip, *args], check=False, timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                pass                                          # el semáforo nunca frena la capa crítica
        return l
