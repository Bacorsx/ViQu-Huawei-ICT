"""Presupuesto de enlace LoRa (915 MHz) con relieve: pérdida por terreno multiobstáculo y margen sobre el límite de
demodulación. Lo usan el planificador de la red (herramientas/planificar_red.py) y la simulación (simulacion/red.py).

    RSSI   = P_tx + G_tx + G_rx − cables − [FSPL(d) + pérdida por terreno]
    SNR    = RSSI − piso de ruido (BW 125 kHz, figura de ruido 6 dB)
    margen = SNR − límite de demodulación del SF (Semtech: SF7 −7,5 dB … SF12 −20 dB)

Pérdida por terreno: método de Deygout (ITU-R P.526) con el obstáculo principal y uno a cada lado, sobre un perfil
con curvatura terrestre (k = 4/3). Es más conservador que el filo de cuchillo único que usaba la versión anterior,
porque en una quebrada encajonada la señal cruza varias lomas. Sigue siendo una estimación de escritorio: el modelo de
relieve (30 m) suaviza crestas y no ve vegetación ni construcciones; por eso un enlace se da por «cerrado» solo con
margen ≥ config.RED["margen_min_db"], y se confirma midiendo RSSI/SNR en terreno (TRL 5).
"""
from __future__ import annotations

import math

import numpy as np

R_TIERRA_KM = 6371.0
K_TIERRA = 4 / 3
NF_DB = 6.0
LIMITE_SNR = {7: -7.5, 8: -10.0, 9: -12.5, 10: -15.0, 11: -17.5, 12: -20.0}


def piso_ruido_dbm(bw_hz: float = 125e3, nf_db: float = NF_DB) -> float:
    return -174 + 10 * math.log10(bw_hz) + nf_db


def sensibilidad_dbm(sf: int, bw_hz: float = 125e3) -> float:
    """Potencia mínima que se demodula (≈ hoja de datos del SX1262: SF10 ≈ −132 dBm a 125 kHz)."""
    return piso_ruido_dbm(bw_hz) + LIMITE_SNR[sf]


def fspl_db(d_km: float, f_mhz: float = 915.0) -> float:
    return 20 * math.log10(max(d_km, 0.01)) + 20 * math.log10(f_mhz) + 32.44


def _j(v: float) -> float:
    """Pérdida de un filo de cuchillo (ITU-R P.526-15, ec. 31)."""
    if v <= -0.78:
        return 0.0
    return 6.9 + 20 * math.log10(math.sqrt((v - 0.1) ** 2 + 1) + v - 0.1)


def _peor_obstaculo(x: np.ndarray, z: np.ndarray, i0: int, i1: int, lam_m: float) -> tuple[int, float]:
    """Índice y parámetro v del obstáculo más severo entre i0 e i1 (sin incluirlos)."""
    if i1 - i0 < 2:
        return -1, -99.0
    xs, zs = x[i0 + 1:i1], z[i0 + 1:i1]
    d1, d2 = xs - x[i0], x[i1] - xs
    linea = z[i0] + (z[i1] - z[i0]) * d1 / (x[i1] - x[i0])
    v = (zs - linea) * np.sqrt(2 * (d1 + d2) / (lam_m * d1 * d2))
    k = int(np.argmax(v))
    return i0 + 1 + k, float(v[k])


def perdida_terreno_db(x_m: np.ndarray, z_m: np.ndarray, f_mhz: float = 915.0) -> dict:
    """Pérdida por difracción de un perfil (x en metros desde el transmisor, z = cota + antena en los extremos y cota
    del terreno + abultamiento terrestre en el medio). Devuelve la pérdida y el despeje de Fresnel más desfavorable."""
    lam = 299.792458 / f_mhz
    n = len(x_m)
    ip, vp = _peor_obstaculo(x_m, z_m, 0, n - 1, lam)
    if ip < 0:
        return {"perdida_db": 0.0, "v_max": -99.0, "linea_de_vista": True}
    perdida = _j(vp)
    if vp > -0.78:                                   # Deygout: un obstáculo secundario a cada lado del principal
        for a, b in ((0, ip), (ip, n - 1)):
            _, vs = _peor_obstaculo(x_m, z_m, a, b, lam)
            perdida += _j(vs)
    return {"perdida_db": round(perdida, 1), "v_max": round(vp, 2), "linea_de_vista": vp <= -0.78}


def perfil(cota_fn, a: tuple, ha_m: float, b: tuple, hb_m: float, paso_m: float = 30.0) -> tuple[np.ndarray, np.ndarray]:
    """Perfil entre a=(lat, lon) y b, cada `paso_m`, con la altura de antena en los extremos y la curvatura terrestre.
    `cota_fn(lats, lons)` devuelve la cota del terreno (vectorizada)."""
    d_km = distancia_km(a, b)
    n = max(int(d_km * 1000 / paso_m), 2)
    t = np.linspace(0.0, 1.0, n + 1)
    lats, lons = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
    z = np.asarray(cota_fn(lats, lons), dtype=float)
    x = t * d_km * 1000
    d1, d2 = x / 1000, (d_km - x / 1000)
    z = z + d1 * d2 / (2 * K_TIERRA * R_TIERRA_KM) * 1000      # abultamiento de la Tierra (m)
    z[0] += ha_m
    z[-1] += hb_m
    return x, z


def distancia_km(a: tuple, b: tuple) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * R_TIERRA_KM * math.asin(math.sqrt(h))


def presupuesto(d_km: float, perdida_terreno: float, sf: int, tx_dbm: float, g_tx_dbi: float, g_rx_dbi: float,
                cables_db: float = 1.0, bw_hz: float = 125e3, f_mhz: float = 915.0) -> dict:
    """RSSI, SNR y margen (dB sobre el límite de demodulación) de un salto."""
    rssi = tx_dbm + g_tx_dbi + g_rx_dbi - cables_db - fspl_db(d_km, f_mhz) - perdida_terreno
    snr = rssi - piso_ruido_dbm(bw_hz)
    return {"rssi_dbm": round(rssi, 1), "snr_db": round(snr, 1), "margen_db": round(snr - LIMITE_SNR[sf], 1)}
