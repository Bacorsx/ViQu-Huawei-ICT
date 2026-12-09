"""Simulador por lotes: 180 días de historia en ~1 minuto, para entrenar el modelo.

Correr el firmware real 180 días acelerado tomaría horas, así que este módulo
reproduce en Python la misma lógica del nodo (firmware/src/NodoApp.cpp y
HalSim.cpp: modelo de sensores, mediana y modo rápido, búfer) y el mismo modelo
de enlace del medio virtual, y pasa cada mensaje por la misma ingesta y capa
crítica del gateway. La validación del código real se hace con simulacion/lanzar.py.

Diferencias conocidas con la corrida con firmware: no simula anuncios ni
solicitudes de ruta de Reticulum ni colisiones; el tamaño de cada paquete sí
corresponde al de Reticulum (cabecera + token cifrado).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as C
from comun import telemetria as T
from comun.isoterma import IsotermaOperativa
from gateway.capa_critica import CapaCritica, ARCHIVO_ALERTAS
from gateway.ingesta import Ingesta, guardar_bronze
from simulacion.red import Enlace, ganancia_par, haversine_km, tiempo_aire_s

RUTAS = {nid: [nid, *cfg["via"], 0] for nid, cfg in C.NODOS_BASE.items()}
# camino alternativo (herramientas/planificar_red.py): Reticulum usa otra ruta conocida si la principal falla
RUTAS_RESPALDO = {nid: [nid, *cfg["via_respaldo"], 0] for nid, cfg in C.NODOS_BASE.items() if cfg.get("via_respaldo")}
# LiFePO4 (docs/HARDWARE.md): sensor 1 × 32650 de 6 Ah, repetidor 2 × 32650 (12 Ah, escucha siempre)
CAPACIDAD = {"sensor": 6000.0, "relay": 12000.0}
PANEL_MA = {"sensor": 420.0, "relay": 700.0}
# reposo según la placa (config.NODO_PLACAS): T-Beam + powerTimer (banco) o placa propia ViQu V2 (docs/NODO_V2.md)
_PLACA = C.NODO_PLACAS[C.NODO_PLACA]
BASE_MA = {"apagado": _PLACA["reposo_ma"], "deep_sleep": _PLACA["deep_sleep_ma"], "relay": 22.0}   # RX continua
DESPIERTO_MAS = 90.0 * 5.0 / 3600.0        # mAh por ciclo despierto: ~5 s a 90 mA (arranque, radar 3 s, Reticulum)


def consumo_diario_mah(placa: str, intervalo_s: int = 300, gps_s: float = 30.0, gps_ma: float = 25.0) -> float:
    """Consumo de un nodo sensor en seco (mAh/día): ciclos despierto + reposo entre ciclos + una sincronización GPS."""
    p = C.NODO_PLACAS[placa]
    ciclos = 86400 / intervalo_s
    despierto_h = ciclos * 5.0 / 3600
    return ciclos * DESPIERTO_MAS + (24 - despierto_h) * p["reposo_ma"] + gps_s / 3600 * gps_ma


def enlaces(sf: int) -> dict:
    pos = {nid: (v["lat"], v["lon"]) for nid, v in C.NODOS_BASE.items()} | {0: (C.GATEWAY["lat"], C.GATEWAY["lon"])}
    return {(a, b): Enlace(str(a), str(b), haversine_km(pos[a], pos[b]), C.PERDIDA_TERRENO_DB[(min(a, b), max(a, b))], sf,
                           ganancia_dbi=ganancia_par(a, b))
            for r in [*RUTAS.values(), *RUTAS_RESPALDO.values()] for a, b in zip(r[:-1], r[1:])}


def mv(soc: float) -> int:
    """Curva de una celda LiFePO4 (igual que HalSim::bateria_mv): meseta ~3,2–3,3 V."""
    soc = min(max(soc, 0.0), 1.0)
    return int(min(3600, 2800 + 400 * soc ** 0.25 + 150 * soc ** 12))


def medir_nivel(rng, altura: float, nivel: float, temp: float) -> tuple[int, int]:
    """Mismo modelo que HalSim::medir_nivel: radar HLK-LD2413 (±3 mm) y, sin eco, JSN-SR04T compensado por el DS18B20.
    Devuelve (distancia en cm o SIN_ECO, flags)."""
    real, crecida = altura - nivel, nivel > 80.0
    if rng.random() >= (0.02 if crecida else 0.003):
        return int(round(max(real + rng.normal(0, 0.3), 15))), 0
    flags = T.FLAG_NIVEL_RESPALDO
    sin_temp = rng.random() < 0.01
    t_usada = 20.0 if sin_temp else temp + rng.normal(0, 0.5)
    if sin_temp:
        flags |= T.FLAG_SIN_TEMP
    d = real * (331.3 + 0.606 * temp) / (331.3 + 0.606 * t_usada) + rng.normal(0, 1.2)
    r = rng.random()
    if r < (0.15 if crecida else 0.004):
        return T.SIN_ECO, T.FLAG_FALLA_NIVEL
    if r < (0.20 if crecida else 0.014):
        d = 25 + rng.random() * (altura * 0.8 - 25)
    return int(round(max(d, 20))), flags


class RedSimulada:
    """Los equipos del piloto (N01, N02, N03) y el gateway, minuto a minuto, sobre un escenario físico.

    La usan la simulación por lotes (`simular`, toda la historia de una vez) y la corrida en vivo
    (simulacion/en_vivo.py, al ritmo de un reloj). Cada minuto: energía de cada nodo, medición y transmisión
    adaptativa (misma lógica que firmware/src/NodoApp.cpp), transporte por la malla (cada salto con su tiempo en el
    aire y su probabilidad de entrega) y, en el gateway, verificación de la trama (gateway/ingesta.py) y capa
    crítica (gateway/capa_critica.py)."""

    def __init__(self, esc: pd.DataFrame, ingesta: Ingesta, critica: CapaCritica, semilla: int = 11, sf: int = 10,
                 seq_inicial: dict[int, int] | None = None):
        self.rng = rng = np.random.default_rng(semilla)
        maestra = bytes.fromhex(C.CLAVE_MAESTRA_HEX)
        self.claves = {nid: T.derivar_clave_nodo(maestra, nid) for nid in C.NODOS_BASE}
        self.sf, self.enl = sf, enlaces(sf)
        # copias propias y escribibles: la corrida en vivo recalcula el escenario desde el minuto actual (en_vivo.py)
        self.col = {c: np.array(esc[c].to_numpy(), copy=True) for c in esc.columns if c != "ts"}
        self.epoch = self.col["epoch"]
        self.n = len(self.epoch)
        self.ingesta, self.critica = ingesta, critica
        self.estado = {nid: {"seq": 0, "soc": rng.uniform(0.8, 0.95), "balde": 0.0, "ventana": [], "med_prev": None,
                             "rapido_hasta": -1, "trip": False, "prox": int(self.epoch[0] + rng.integers(0, 300))}
                       for nid in C.NODOS_BASE}
        self.falla_radar: set[int] = set()          # radares con falla provocada (simulacion/terreno.FALLAS)
        for nid, seq in (seq_inicial or {}).items():   # el nodo guarda su seq en la flash: sigue donde iba
            if nid in self.estado:
                self.estado[nid]["seq"] = int(seq)

    def paso(self, i: int, apagados: frozenset = frozenset()) -> tuple[list, list, list]:
        """Minuto i del escenario. `apagados`: nodos desconectados (no miden ni retransmiten; la batería sigue).
        Devuelve (registros aceptados por el gateway, rechazos, transmisiones (nid, seq, t, entregado))."""
        rng, col, sf, enl = self.rng, self.col, self.sf, self.enl
        regs, rech, txs = [], [], []
        t = int(self.epoch[i])
        for nid, cfg in C.NODOS_BASE.items():
            s = f"n{nid:02d}" if cfg["rol"] == "sensor" else "n01"
            e = self.estado[nid]
            sensor = cfg["rol"] == "sensor"
            # energía por minuto: panel solar menos consumo base (powerTimer, deep sleep o recepción continua)
            sol = col[f"sol_n{nid:02d}"][i]
            rol = cfg["rol"]
            base = BASE_MA["relay"] if not sensor else BASE_MA["deep_sleep" if t < e["rapido_hasta"] else "apagado"]
            e["soc"] = min(1.0, e["soc"] + (PANEL_MA[rol] * sol * 0.75 - base) / 60 / CAPACIDAD[rol])
            if sensor:
                e["balde"] += col[f"lluvia_{s}"][i] / 60
            if t < e["prox"] or nid in apagados:
                continue

            flags = 0
            if sensor:
                altura = cfg["altura_sensor_cm"]
                nivel, temp = col[f"nivel_{s}"][i], col[f"temp_{s}"][i]
                if nid in self.falla_radar and rng.random() < 0.6:   # falla: ecos falsos (lecturas erráticas)
                    nivel = rng.uniform(0, altura * 0.95)
                dist, f_nivel = medir_nivel(rng, altura, nivel, temp)
                flags |= f_nivel
                ok = dist != T.SIN_ECO
                e["soc"] -= DESPIERTO_MAS / CAPACIDAD["sensor"]
                pulsos = int(e["balde"] // 0.2); e["balde"] -= pulsos * 0.2
                lluvia = pulsos * 0.2
                if lluvia >= 0.2:                # la lluvia también activa el modo rápido (NodoApp::ciclo_sensor)
                    e["rapido_hasta"] = t + 1800
                hum = max(0.0, col[f"humedad_{s}"][i] + rng.normal(0, 0.4))
                if nid == 1 and nivel > 110:
                    e["trip"] = True
                if e["trip"]:
                    flags |= T.FLAG_TRIP_WIRE
                    if not e.get("trip_previo"):      # acelera solo al detectarse el corte (NodoApp::ciclo_sensor)
                        e["rapido_hasta"] = t + 1800
                e["trip_previo"] = e["trip"]
                if ok:   # misma lógica de transmisión adaptativa que NodoApp::ciclo_sensor
                    e["ventana"] = (e["ventana"] + [dist])[-3:]
                    med = float(sorted(e["ventana"])[len(e["ventana"]) // 2])
                    if e["med_prev"] is not None and abs(med - e["med_prev"]) > 4.0:
                        e["rapido_hasta"] = t + 1800
                    e["med_prev"] = med
                # geófono SM-24: misma lógica de umbrales que NodoApp::ciclo_sensor (viaja como dos flags)
                vib = col[f"vib_{s}"][i] * np.exp(0.15 * rng.normal())
                if vib >= C.VIBRACION["amarillo"]["vib_um_s"]:
                    flags |= T.FLAG_VIB_AMARILLO
                    e["rapido_hasta"] = t + 1800
                if vib >= C.VIBRACION["rojo"]["vib_um_s"]:
                    flags |= T.FLAG_VIB_ROJO
                rapido = t < e["rapido_hasta"]
                if rapido:
                    flags |= T.FLAG_MODO_RAPIDO
                intervalo = C.INTERVALO_RAPIDO_S if rapido else C.INTERVALO_NORMAL_S
            else:
                dist, lluvia, hum, intervalo, flags = T.SIN_ECO, 0.0, None, 900, T.FLAG_REPETIDOR
            bat = mv(e["soc"])
            if bat < 3100:                       # ConfigNodo::bateria_baja_mv (LiFePO4)
                flags |= T.FLAG_BATERIA_BAJA
            if e["seq"] == e.setdefault("seq0", e["seq"]):
                flags |= T.FLAG_REINICIO
            lectura = T.Lectura(nid, e["seq"], t, bat, dist, lluvia, hum, flags)
            msg = T.codificar(lectura, self.claves[nid])
            e["seq"] += 1
            e["prox"] = t + intervalo + int(rng.integers(-2, 3))

            # transporte por la malla: cada salto con su tiempo en el aire y probabilidad de entrega
            t_rx, entregado, rssi, snr = float(t) + 2.0, False, None, None   # ~2 s: arranque y medición
            for ruta in [RUTAS[nid], *([RUTAS_RESPALDO[nid]] if nid in RUTAS_RESPALDO else [])]:
                bytes_aire = T.bytes_reticulum(via_transporte=len(ruta) > 2)
                entregado = True
                for a, b in zip(ruta[:-1], ruta[1:]):
                    if b in apagados:            # el repetidor desconectado no retransmite
                        entregado = False
                        break
                    okk, rssi, snr = enl[(a, b)].transmitir(rng, col[f"lluvia_{s}"][i] if sensor else 0)
                    e["soc"] -= 120 * tiempo_aire_s(bytes_aire + 1, sf) / 3600 / CAPACIDAD[cfg["rol"]]
                    t_rx += tiempo_aire_s(bytes_aire + 1, sf) + rng.uniform(0.05, 0.3) + (rng.uniform(0.2, 1.2) if a != ruta[0] else 0)
                    if not okk:
                        entregado = False
                        break
                if entregado:
                    break
            e["ultimo"] = {"t": t, "seq": lectura.seq, "bateria_mv": bat, "entregado": entregado,
                           "rssi_dbm": None if rssi is None else round(float(rssi), 1), "flags": flags}
            txs.append((nid, lectura.seq, t, entregado))
            if not entregado:
                continue
            meta = {"rx_epoch": t_rx, "rssi_dbm": round(rssi, 1), "snr_db": round(snr, 1), "saltos": len(ruta) - 1, "bytes_aire": bytes_aire}
            for copia in range(2 if (len(ruta) > 2 and rng.random() < 0.02) else 1):   # copia duplicada en la malla
                reg, mal = self.ingesta.procesar(msg, meta)
                if mal:
                    rech.append(mal)
                    continue
                regs.append(reg)
                self.critica.procesar(reg)
        self.critica.vigilar(t)              # sensores que callaron (p. ej. arrastrados por la catástrofe): pérdida de señal
        return regs, rech, txs


def simular(esc: pd.DataFrame, semilla: int = 11, sf: int = 10, verbose: bool = True) -> dict:
    """Toda la historia de una vez (para entrenar el modelo): Bronze del gateway en C.BRONZE y alertas firmadas."""
    ARCHIVO_ALERTAS.unlink(missing_ok=True)
    # cada corrida parte con nodos nuevos; la isoterma del umbral regional es la de referencia del escenario histórico
    red = RedSimulada(esc, Ingesta(archivo_seq=None),
                      CapaCritica(isoterma=IsotermaOperativa(C.UMBRAL_REGIONAL["isoterma_ref_m"], "referencia")), semilla, sf)
    buf, rech, tx_log = [], [], []
    for i in range(red.n):
        r, m, tx = red.paso(i)
        buf += r
        rech += m
        tx_log += tx
        if len(buf) >= 20000:
            guardar_bronze(buf, rech, f"{i:08d}")
            buf, rech = [], []
    guardar_bronze(buf, rech, f"{red.n:08d}")
    tx = pd.DataFrame(tx_log, columns=["node_id", "seq", "ts", "entregado"])
    tx.to_csv(C.DATOS / "transmisiones.csv", index=False)
    pdr = tx.groupby("node_id")["entregado"].mean().round(3).to_dict()
    if verbose:
        print(f"Lote: {len(tx)} mensajes, PDR por nodo {pdr}")
    return {"mensajes": len(tx), "pdr": pdr}
