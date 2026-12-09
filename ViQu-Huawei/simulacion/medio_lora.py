"""Medio LoRa virtual: simula el aire entre los radios de la malla.

Cada radio (nodos con LoRaVirtualInterface en C++, gateway con la interfaz
personalizada de Reticulum en Python) envía aquí sus paquetes. El medio:

  * calcula el tiempo en el aire (SF, BW, CR; encabezado RNode de 1 byte y
    división en dos tramas sobre 254 B, igual que el firmware RNode);
  * aplica el modelo de enlace de simulacion/red.py (pérdida por trayecto y
    terreno, sombra lenta, desvanecimiento rápido) para cada receptor;
  * descarta lo que llega a radios dormidos o transmitiendo (half-duplex);
  * detecta colisiones (traslape con menos de 6 dB de diferencia: sin captura);
  * hace escucha antes de transmitir (CAD) con espera aleatoria, como el firmware;
  * entrega a cada receptor el paquete con su RSSI y SNR, tras el tiempo en el aire.

El tiempo corre acelerado por `factor`: un paquete de 1,3 s en el aire tarda
1,3/factor s reales. Todo queda en datos/aire.jsonl para el panel y la evaluación.

  python -m simulacion.medio_lora --factor 60 --t0-virtual 1789700000 --t0-real <unix>
"""
from __future__ import annotations

import argparse
import asyncio
import json
import numpy as np
import struct
import time
from pathlib import Path

import config as C
from simulacion.red import Enlace, ganancia_par, haversine_km, LIMITE_SNR, tiempo_aire_s

NOMBRES = {0: "GW"} | {nid: f"N{nid:02d}" for nid in C.NODOS_BASE}
TIPOS_RNS = {0: "DATA", 1: "ANNOUNCE", 2: "LINKREQUEST", 3: "PROOF"}
CAPTURA_DB = 6.0


def construir_enlaces(sf: int) -> dict:
    pos = {nid: (v["lat"], v["lon"]) for nid, v in C.NODOS_BASE.items()} | {0: (C.GATEWAY["lat"], C.GATEWAY["lon"])}
    enl = {}
    for a in pos:
        for b in pos:
            if a == b:
                continue
            perdida = C.PERDIDA_TERRENO_DB.get((min(a, b), max(a, b)), 80.0)   # sin entrada = fuera de alcance
            enl[(a, b)] = Enlace(NOMBRES[a], NOMBRES[b], haversine_km(pos[a], pos[b]), perdida, sf,
                                 ganancia_dbi=ganancia_par(a, b))
    return enl


def describir_rns(paquete: bytes) -> dict:
    """Lectura del encabezado Reticulum (sin descifrar) para el registro de tráfico."""
    if len(paquete) < 19:
        return {"tipo": "?"}
    flags, hops = paquete[0], paquete[1]
    header2 = (flags >> 6) & 1
    dest = paquete[18:34] if header2 else paquete[2:18]
    return {"tipo": TIPOS_RNS.get(flags & 0b11, "?"), "saltos_rns": hops, "header2": bool(header2), "dest": dest.hex()[:12]}


class Medio(asyncio.DatagramProtocol):
    def __init__(self, a):
        self.a = a
        self.rng = np.random.default_rng(a.semilla)
        self.enlaces = construir_enlaces(a.sf)
        self.radios: dict[int, dict] = {}
        self.en_aire: list[dict] = []
        self.registro = open(Path(a.registro), "a", encoding="utf-8")
        self.n = 0

    # reloj virtual ------------------------------------------------------------
    def t_virtual(self, t_real=None):
        return self.a.t0_virtual + ((t_real or time.time()) - self.a.t0_real) * self.a.factor

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if len(data) < 2:
            return
        tipo, rid = chr(data[0]), data[1]
        r = self.radios.setdefault(rid, {"addr": addr, "activo": True})
        r["addr"] = addr
        if tipo == "H":
            print(f"[medio] registrado {NOMBRES.get(rid, rid)} desde {addr}", flush=True)
        elif tipo == "S":
            r["activo"] = bool(data[2])
        elif tipo == "T":
            self.transmitir(rid, data[2:], intento=0)

    # transmisión -------------------------------------------------------------
    def escucha_actividad(self, rid: int, ahora: float) -> bool:
        for tx in self.en_aire:
            if tx["ini"] <= ahora < tx["fin"] and tx["src"] != rid:
                snr = tx["rx"].get(rid, {}).get("snr", -99)
                if snr > LIMITE_SNR[self.a.sf] - 2:      # el CAD detecta preámbulos cerca del límite
                    return True
        return False

    def transmitir(self, rid: int, paquete: bytes, intento: int):
        ahora = time.time()
        if self.a.csma and intento < 6 and self.escucha_actividad(rid, ahora):
            espera = (0.04 + self.rng.random() * 0.2) / self.a.factor   # 40–240 ms del firmware, en tiempo virtual
            asyncio.get_running_loop().call_later(espera, self.transmitir, rid, paquete, intento + 1)
            return
        tramas = [paquete] if len(paquete) <= 254 else [paquete[:254], paquete[254:]]
        # un radio transmite de a una trama: lo que envía mientras transmite queda en cola
        t = max(ahora, self.radios[rid].get("libre", 0.0))
        for i, fr in enumerate(tramas):
            ta = tiempo_aire_s(len(fr) + 1, self.a.sf)
            dur = ta / self.a.factor
            tx = {"id": self.n, "src": rid, "ini": t, "fin": t + dur, "bytes": len(fr) + 1, "ta": ta,
                  "parte": i, "total": len(tramas), "rx": {}, "info": describir_rns(paquete), "len_rns": len(paquete)}
            self.n += 1
            for dst in self.radios:
                if dst == rid:
                    continue
                ok, rssi, snr = self.enlaces[(rid, dst)].transmitir(self.rng)
                tx["rx"][dst] = {"demod": ok, "rssi": round(rssi, 1), "snr": round(snr, 1)}
            self.en_aire.append(tx)
            self.radios[rid]["libre"] = t + dur
            ultimo = i == len(tramas) - 1
            asyncio.get_running_loop().call_at(
                asyncio.get_running_loop().time() + (t + dur - ahora),
                self.finalizar, tx, paquete if ultimo else None)
            t += dur

    def finalizar(self, tx: dict, paquete_completo: bytes | None):
        resultados = {}
        for dst, rx in tx["rx"].items():
            radio = self.radios.get(dst, {})
            if not radio.get("activo", False):
                estado = "dormido"
            elif any(o["src"] == dst and o["ini"] < tx["fin"] and o["fin"] > tx["ini"] for o in self.en_aire):
                estado = "ocupado"          # el receptor estaba transmitiendo (half-duplex)
            elif not rx["demod"]:
                estado = "perdido"
            elif any(o is not tx and o["src"] != dst and o["ini"] < tx["fin"] and o["fin"] > tx["ini"]
                     and o["rx"].get(dst, {}).get("rssi", -200) > rx["rssi"] - CAPTURA_DB for o in self.en_aire):
                estado = "colision"
            else:
                estado = "ok"
            rx["estado"] = estado
            resultados[NOMBRES.get(dst, dst)] = {"estado": estado, "rssi": rx["rssi"], "snr": rx["snr"]}
            if estado == "ok" and paquete_completo is not None and tx["parte"] == tx["total"] - 1:
                msg = b"R" + struct.pack(">ff", rx["rssi"], rx["snr"]) + paquete_completo
                self.transport.sendto(msg, radio["addr"])
        self.registro.write(json.dumps({
            "t": round(self.t_virtual(tx["ini"]), 2), "src": NOMBRES.get(tx["src"], tx["src"]), "bytes": tx["bytes"],
            "bytes_rns": tx["len_rns"], "parte": tx["parte"], "aire_ms": round(tx["ta"] * 1000, 1), **tx["info"],
            "rx": resultados}) + "\n")
        self.registro.flush()
        limite = time.time() - 5.0
        self.en_aire = [o for o in self.en_aire if o["fin"] > limite]


async def principal(a):
    loop = asyncio.get_running_loop()
    await loop.create_datagram_endpoint(lambda: Medio(a), local_addr=("127.0.0.1", a.puerto))
    print(f"[medio] escuchando en 127.0.0.1:{a.puerto} · SF{a.sf} · x{a.factor:g}", flush=True)
    await asyncio.Event().wait()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=47000)
    ap.add_argument("--sf", type=int, default=10)
    ap.add_argument("--factor", type=float, default=60)
    ap.add_argument("--t0-virtual", type=float, required=True)
    ap.add_argument("--t0-real", type=float, required=True)
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--sin-csma", dest="csma", action="store_false")
    ap.add_argument("--registro", default=str(C.DATOS / "aire.jsonl"))
    asyncio.run(principal(ap.parse_args()))
