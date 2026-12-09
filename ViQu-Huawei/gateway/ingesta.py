"""Ingesta en el gateway (OE2): verificación por nodo y paso a registro estructurado.

Reticulum entrega el mensaje ya descifrado. Aquí se verifica:
  1. el MAC del nodo (autenticidad, docs/TRAMA.md §4);
  2. que el `seq` avance: con la reserva del nodo (NodoApp::nuevo_seq) el contador solo sube, aun tras un corte de
     energía, así que una trama con `seq` ≤ al último aceptado es una copia de la malla o una repetición. Se toleran
     las que llegan desordenadas: `seq` dentro de los últimos VENTANA_SEQ, no vista antes y con hora reciente;
  3. que la hora sea plausible (no del futuro).
El último `seq` aceptado de cada nodo se guarda en disco (sobrevive a un reinicio del gateway). Lo válido va a Bronze;
lo inválido, a cuarentena con el motivo.
"""
from __future__ import annotations

import json
import os
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

import pandas as pd

import config as C
from comun import almacen
from comun import telemetria as T

CLAVE_MAESTRA = bytes.fromhex(C.CLAVE_MAESTRA_HEX)
CLAVES = {nid: T.derivar_clave_nodo(CLAVE_MAESTRA, nid) for nid in C.NODOS}
ARCHIVO_SEQ = C.DATOS / "ultimo_seq.json"
VENTANA_SEQ = 64            # tramas desordenadas que se aceptan por detrás del último seq
FRESCURA_S = 3600           # una trama atrasada solo se acepta si se midió hace menos de 1 h
FUTURO_MAX_S = 300          # tolerancia del reloj del nodo hacia adelante


class Ingesta:
    def __init__(self, claves: dict[int, bytes] | None = None, archivo_seq=None):
        self.claves = claves if claves is not None else CLAVES
        self.vistos: dict[int, deque] = defaultdict(lambda: deque(maxlen=4 * VENTANA_SEQ))
        self.archivo_seq = archivo_seq if archivo_seq is not None else ARCHIVO_SEQ
        self.ultimo: dict[int, int] = self._cargar()
        self._lock = threading.Lock()
        self._sucio = False

    def _cargar(self) -> dict[int, int]:
        try:
            return {int(k): int(v) for k, v in json.loads(self.archivo_seq.read_text(encoding="utf-8")).items()}
        except (OSError, ValueError, AttributeError):
            return {}

    def guardar(self) -> None:
        """Persistencia atómica del último seq de cada nodo (la llama el gateway al volcar)."""
        if not self._sucio or self.archivo_seq is None:
            return
        tmp = self.archivo_seq.with_suffix(".tmp")
        tmp.write_text(json.dumps({str(k): v for k, v in self.ultimo.items()}), encoding="utf-8")
        os.replace(tmp, self.archivo_seq)
        self._sucio = False

    def reiniciar_nodo(self, nid: int) -> None:
        """Para un nodo reaprovisionado (flash borrada): su seq vuelve a empezar."""
        self.ultimo.pop(nid, None)
        self.vistos.pop(nid, None)
        self._sucio = True
        self.guardar()

    def _verificar_seq(self, l: T.Lectura, rx: float) -> str | None:
        """None si se acepta; si no, el motivo. Marca duplicado con el prefijo 'dup:'."""
        nid, ult = l.node_id, self.ultimo.get(l.node_id)
        if l.seq in self.vistos[nid]:
            return f"dup:secuencia repetida (N{nid:02d} seq {l.seq})"
        if ult is None or l.seq > ult:
            return None
        if l.seq > ult - VENTANA_SEQ and (l.flags & T.FLAG_SIN_HORA or abs(rx - l.timestamp) <= FRESCURA_S):
            return None                                   # llegó desordenada por la malla
        return f"seq {l.seq} ≤ último aceptado {ult} de N{nid:02d}: posible repetición de una trama capturada"

    def procesar(self, payload: bytes, meta: dict) -> tuple[dict | None, dict | None]:
        """meta: rx_epoch, rssi_dbm, snr_db, saltos, bytes_aire. Devuelve (registro, rechazo)."""
        t0 = time.perf_counter()
        base = {k: meta.get(k) for k in ("rx_epoch", "rssi_dbm", "snr_db", "saltos", "bytes_aire")}
        base["payload_hex"] = payload.hex()
        try:
            nid = T.node_id_de(payload)
            if nid not in self.claves:
                raise T.MensajeInvalido(f"nodo {nid} no registrado")
            l = T.decodificar(payload, self.claves[nid])
        except T.MensajeInvalido as e:
            return None, {**base, "motivo": str(e)}
        rx = meta["rx_epoch"]
        if not l.flags & T.FLAG_SIN_HORA and l.timestamp > rx + FUTURO_MAX_S:
            return None, {**base, "motivo": f"hora de la trama {int(l.timestamp - rx)} s en el futuro (N{nid:02d})"}
        with self._lock:
            motivo = self._verificar_seq(l, rx)
            if motivo is not None:
                dup = motivo.startswith("dup:")
                return None, {**base, "motivo": motivo[4:] if dup else motivo, **({"duplicado": True} if dup else {})}
            self.vistos[nid].append(l.seq)
            if l.seq > self.ultimo.get(nid, -1):
                self.ultimo[nid] = l.seq
                self._sucio = True
        reg = {**base, **l.a_dict()}
        if l.flags & T.FLAG_SIN_HORA:                  # reloj del nodo sin sincronizar
            reg["timestamp"] = int(rx)
        reg["latencia_s"] = round(rx - reg["timestamp"], 3)
        reg["via_node"] = meta.get("via_node", 2 if (meta.get("saltos") or 1) > 1 else 0)
        reg["proc_ms"] = round((time.perf_counter() - t0) * 1000, 3)
        return reg, None


def guardar_bronze(registros: list[dict], rechazados: list[dict], etiqueta: str | None = None) -> None:
    """Escribe un lote en Bronze, particionado por fecha de recepción."""
    etiqueta = etiqueta or datetime.now(timezone.utc).strftime("%H%M%S%f")
    if registros:
        df = pd.DataFrame(registros)
        df["fecha"] = pd.to_datetime(df["rx_epoch"], unit="s", utc=True).dt.strftime("%Y-%m-%d")
        for fecha, parte in df.groupby("fecha"):
            almacen.guardar_archivo(parte.drop(columns="fecha"), C.BRONZE / f"fecha={fecha}", f"lote-{etiqueta}")
    rech = [r for r in rechazados if not r.get("duplicado")]
    if rech:
        almacen.guardar_archivo(pd.DataFrame(rech), C.CUARENTENA, f"rechazados-{etiqueta}")
