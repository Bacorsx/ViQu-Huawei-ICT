"""Entrada de datos a la base de la central (PostgreSQL, la única base del sistema).

  python -m central.carga                 # migra el esquema, carga equipos, el Bronze local y el registro de alertas

  * Tramas de los gateways → bronze_trama. En operación llegan por POST /central/bronze (central/api.py, desde
    gateway/reenvio.py); en simulación se cargan desde el Bronze local del gateway (Parquet).
  * Registro de alertas firmado → gold_alerta, solo si su cadena HMAC verifica completa.
Todo es idempotente: volver a cargar no duplica filas (clave (node_id, seq) y (node_id, ts)).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

import config as C
from comun import almacen as A
from comun import auditoria

COLUMNAS = ["gateway", "node_id", "seq", "ts", "rx", "bateria_mv", "distancia_cm", "lluvia_mm", "humedad_pct", "flags",
            "flags_txt", "vib_nivel", "rssi_dbm", "snr_db", "saltos", "via_node", "latencia_s", "proc_ms", "bytes_aire",
            "payload_hex"]
MINIMOS = {"node_id", "seq", "timestamp", "rx_epoch", "payload_hex"}


def _num(v, tipo=float):
    return None if v is None or (isinstance(v, float) and v != v) else tipo(v)


def _fila(r: dict, gateway: str) -> tuple:
    ts = pd.Timestamp(int(r["timestamp"]), unit="s", tz="UTC")
    rx = pd.Timestamp(float(r["rx_epoch"]), unit="s", tz="UTC")
    return (str(r.get("gateway") or gateway), int(r["node_id"]), int(r["seq"]), ts, rx, _num(r.get("bateria_mv"), int),
            _num(r.get("distancia_cm"), int), _num(r.get("lluvia_mm")), _num(r.get("humedad_pct")), _num(r.get("flags"), int),
            r.get("flags_txt") or "", _num(r.get("vib_nivel"), int), _num(r.get("rssi_dbm")), _num(r.get("snr_db")),
            _num(r.get("saltos"), int), _num(r.get("via_node"), int), _num(r.get("latencia_s")), _num(r.get("proc_ms")),
            _num(r.get("bytes_aire"), int), r["payload_hex"])


def cargar_registros(registros: list[dict], gateway: str = "GW01") -> int:
    """Registros de un gateway (Ingesta.procesar) → bronze_trama. Devuelve cuántos eran nuevos."""
    validos = [r for r in registros if isinstance(r, dict) and MINIMOS <= r.keys()]
    return A.copiar("bronze_trama", COLUMNAS, [_fila(r, gateway) for r in validos])


def cargar_bronze(carpeta: Path = C.BRONZE, gateway: str = "GW01") -> int:
    """El Bronze local de un gateway (Parquet) → bronze_trama (simulación, o un gateway que se recupera a mano)."""
    df = A.leer_carpeta(carpeta)
    if df.empty:
        return 0
    return cargar_registros(df.astype(object).where(pd.notna(df), None).to_dict("records"), gateway)


def vaciar_simulacion() -> None:
    """Para una historia simulada nueva: la base parte sin tramas ni alertas (cada corrida tiene su propia cadena)."""
    A.ejecutar("TRUNCATE bronze_trama, gold_alerta")


def leer_bronze(desde=None) -> pd.DataFrame:
    """Bronze de la base con las columnas que espera Silver (horas como epoch); con `desde`, solo desde ese instante."""
    return A.consultar("""SELECT node_id, seq, extract(epoch FROM ts)::bigint AS timestamp,
                                 extract(epoch FROM rx)::double precision AS rx_epoch, bateria_mv, distancia_cm, lluvia_mm,
                                 humedad_pct, flags, flags_txt, vib_nivel, rssi_dbm, snr_db, saltos, via_node, latencia_s,
                                 proc_ms, bytes_aire
                          FROM bronze_trama""" + (" WHERE ts >= ?" if desde is not None else ""),
                       [desde] if desde is not None else [])


def cargar_nodos() -> int:
    filas = [{"node_id": k, "nombre": v["nombre"], "rol": v["rol"], "quebrada": v.get("quebrada"), "lat": v["lat"],
              "lon": v["lon"], "altura_sensor_cm": v.get("altura_sensor_cm")} for k, v in C.NODOS.items()]
    filas.append({"node_id": 0, "nombre": C.GATEWAY["nombre"], "rol": "gateway", "quebrada": None,
                  "lat": C.GATEWAY["lat"], "lon": C.GATEWAY["lon"], "altura_sensor_cm": None})
    return A.upsert("nodo", filas, ["node_id"])


def cargar_alertas(archivo: Path = C.DATOS / "alertas_en_vivo.jsonl", gateway: str = "GW01") -> int:
    """Registro de alertas del gateway → gold_alerta, solo si su cadena HMAC verifica completa."""
    if not archivo.exists():
        return 0
    v = auditoria.verificar(archivo)
    if not v["ok"]:
        raise ValueError(f"registro de alertas no verifica: {v['error']}")
    filas = []
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        r = json.loads(linea)
        filas.append((gateway, r["hmac"], r["hmac_prev"], int(r["node_id"]), pd.Timestamp(r["timestamp"], unit="s", tz="UTC"),
                      r["estado"], r.get("cambio"), r.get("confirmado"), r.get("mensaje"), json.dumps(r, ensure_ascii=False)))
    return A.copiar("gold_alerta", ["gateway", "hmac", "hmac_prev", "node_id", "ts", "estado", "cambio", "confirmado",
                                    "mensaje", "registro"], filas)


def preparar_base() -> list[str]:
    """Esquema al día y equipos cargados (lo llama el pipeline y el lanzador de la app)."""
    aplicadas = A.migrar()
    cargar_nodos()
    return aplicadas


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    if not A.PG.disponible():
        raise SystemExit(f"PostgreSQL no disponible: {A.PG.error}")
    print("migraciones aplicadas:", preparar_base() or "ninguna nueva")
    print("tramas nuevas:", cargar_bronze(), "· alertas nuevas:", cargar_alertas())


if __name__ == "__main__":
    main()
