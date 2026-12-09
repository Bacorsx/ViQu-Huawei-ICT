"""Modelo simplificado de enlaces LoRa punto a punto (915 MHz) y de la red multisalto.

RSSI = Ptx + G - [FSPL(d) + pérdida por terreno + sombra lenta + desvanecimiento rápido + lluvia]
SNR  = RSSI - piso de ruido (BW 125 kHz, NF 6 dB)
Probabilidad de recepción por salto: logística en torno al límite de demodulación del SF.

Las pérdidas por terreno de cada par de radios están en config.PERDIDA_TERRENO_DB, calculadas con el relieve real por
herramientas/planificar_red.py (Deygout sobre Copernicus GLO-30, comun/enlace_lora.py); son estimaciones de escritorio
y deben reemplazarse por lo medido en terreno (RSSI/SNR por SF, cf. Hernández Ortiz et al., 2026).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

PTX_DBM = 17.0
GANANCIA_DBI = 4.0               # suma de antenas Tx + Rx
PISO_RUIDO_DBM = -174 + 10 * math.log10(125e3) + 6
LIMITE_SNR = {7: -7.5, 8: -10.0, 9: -12.5, 10: -15.0, 11: -17.5, 12: -20.0}


def haversine_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def fspl_db(d_km, f_mhz=915.0):
    return 20 * math.log10(max(d_km, 0.01)) + 20 * math.log10(f_mhz) + 32.44


def tiempo_aire_s(n_bytes: int, sf: int = 10, bw: float = 125e3, cr: int = 1, preambulo: int = 18) -> float:
    """Tiempo en el aire LoRa (fórmula de Semtech AN1200.13). Preámbulo de 18 símbolos, igual que RNode y el firmware."""
    ts = (2 ** sf) / bw
    de = 1 if (sf >= 11 and bw == 125e3) else 0
    n_payload = 8 + max(math.ceil((8 * n_bytes - 4 * sf + 28 + 16) / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return (preambulo + 4.25) * ts + n_payload * ts


@dataclass
class Enlace:
    origen: str
    destino: str
    d_km: float
    perdida_terreno_db: float
    sf: int = 10
    sigma_lenta: float = 3.0
    sigma_rapida: float = 2.0
    ganancia_dbi: float = GANANCIA_DBI    # antenas Tx + Rx − cables (config.RED["antena"], ganancia_par)
    _sombra: float = field(default=0.0, repr=False)

    def transmitir(self, rng: np.random.Generator, lluvia_mm_h: float = 0.0):
        # sombra lenta (AR(1)) + desvanecimiento rápido + atenuación húmeda
        self._sombra = 0.98 * self._sombra + math.sqrt(1 - 0.98 ** 2) * rng.normal(0, self.sigma_lenta)
        extra_lluvia = min(lluvia_mm_h, 20) * 0.15
        pl = fspl_db(self.d_km) + self.perdida_terreno_db + self._sombra + rng.normal(0, self.sigma_rapida) + extra_lluvia
        rssi = PTX_DBM + self.ganancia_dbi - pl
        snr = rssi - PISO_RUIDO_DBM
        p_ok = 1 / (1 + math.exp(-(snr - LIMITE_SNR[self.sf]) / 1.1))
        ok = rng.random() < p_ok * 0.99            # 1 % colisiones / interferencia
        return ok, rssi, snr


def construir_enlaces(nodos: dict, gateway: dict, perdidas: dict, sf: int = 10) -> dict:
    pos = {f"N{k:02d}": (v["lat"], v["lon"]) for k, v in nodos.items()}
    pos["GW"] = (gateway["lat"], gateway["lon"])
    enlaces = {}
    for (o, d), perd in perdidas.items():
        enlaces[(o, d)] = Enlace(o, d, haversine_km(pos[o], pos[d]), perd, sf)
    return enlaces


def ganancia_par(a: int, b: int) -> float:
    """Ganancia de antenas del par (Tx + Rx) menos los cables, según el rol de cada equipo (id 0 = gateway)."""
    import config as C
    rol = lambda n: "gateway" if n == 0 else C.NODOS_BASE.get(n, {}).get("rol", "sensor")  # noqa: E731
    ant = C.RED["antena"]
    return ant[rol(a)]["ganancia_dbi"] + ant[rol(b)]["ganancia_dbi"] - 2 * C.LORA["perdida_cable_db"]
