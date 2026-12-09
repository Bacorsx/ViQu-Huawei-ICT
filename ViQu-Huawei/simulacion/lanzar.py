"""Lanza la red completa en el PC con el firmware real de los nodos.

  python -m simulacion.lanzar --desde "2026-09-18 00:00" --horas 24 --factor 60

Procesos:
  medio LoRa virtual (Python)  ←→  N01 sensor, N02 repetidor, N03 sensor (firmware C++ nativo)
                               ←→  gateway Reticulum (Python RNS + interfaz LoRa virtual)
Todos comparten un reloj virtual: t_virtual = desde + (t_real − t0_real) × factor.
Resultados en EDGE_DATOS (por defecto datos/): Bronze, aire.jsonl, alertas, logs/.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

import config as C
from comun import telemetria as T
from simulacion import escenario

BIN = C.RAIZ / "firmware" / "build" / "nodo_sim"
TRIP = {1: True, 3: False}


def compilar_firmware():
    if BIN.exists():
        return
    print("Compilando firmware (nativo)…", flush=True)
    subprocess.run(["cmake", "-S", str(C.RAIZ / "firmware"), "-B", str(C.RAIZ / "firmware" / "build")], check=True)
    subprocess.run(["cmake", "--build", str(C.RAIZ / "firmware" / "build"), "-j8"], check=True)


def limpiar():
    for p in (C.BRONZE, C.CUARENTENA, C.DATOS / "nodos", C.DATOS / "logs"):
        shutil.rmtree(p, ignore_errors=True)
    for f in (C.AIRE_LOG, C.DATOS / "alertas_en_vivo.jsonl", C.DATOS / "estado_gateway.json", C.DATOS / "ultimo_seq.json"):
        f.unlink(missing_ok=True)
    for p in (C.BRONZE, C.CUARENTENA, C.DATOS / "nodos", C.DATOS / "logs"):
        p.mkdir(parents=True, exist_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", default="2026-09-18 00:00", help="inicio en hora UTC del escenario")
    ap.add_argument("--horas", type=float, default=24)
    ap.add_argument("--factor", type=float, default=60)
    ap.add_argument("--puerto-medio", type=int, default=47000)
    ap.add_argument("--sin-procesar", dest="procesar", action="store_false")
    ap.add_argument("--rns-src", default=os.environ.get("RNS_SRC", ""), help="carpeta con el código de Reticulum si no está instalado")
    a = ap.parse_args()

    compilar_firmware()
    rutas = {nid: escenario.DIR / f"escenario_n{nid:02d}.csv" for nid in C.NODOS_BASE}
    if not all(r.exists() for r in rutas.values()):
        print("Generando escenario físico…", flush=True)
        escenario.guardar(escenario.generar())
    limpiar()

    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [str(C.RAIZ), a.rns_src, os.environ.get("PYTHONPATH", "")])),
               EDGE_DATOS=str(C.DATOS))
    medio = f"127.0.0.1:{a.puerto_medio}"
    hash_gw = subprocess.run([sys.executable, "-m", "gateway.rns_gateway", "sim", "--solo-hash", "--medio", medio],
                             capture_output=True, text=True, env=env, cwd=C.RAIZ, check=True).stdout.strip().splitlines()[-1]
    print(f"Gateway edgeiot.telemetria = {hash_gw}", flush=True)

    t0v = int(pd.Timestamp(a.desde, tz="UTC").timestamp())
    t0r = time.time() + 6.0
    dur_v = a.horas * 3600
    reloj = ["--t0-virtual", str(t0v), "--t0-real", f"{t0r:.3f}", "--factor", str(a.factor)]
    logs = C.DATOS / "logs"
    procs = []

    def lanzar(nombre, cmd, cwd=C.RAIZ):
        f = open(logs / f"{nombre}.log", "w")
        procs.append((nombre, subprocess.Popen(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT)))

    lanzar("medio", [sys.executable, "-m", "simulacion.medio_lora", "--puerto", str(a.puerto_medio), "--sf", str(C.LORA["sf"]),
                     "--registro", str(C.AIRE_LOG), *reloj])
    time.sleep(1.0)
    lanzar("gateway", [sys.executable, "-m", "gateway.rns_gateway", "sim", "--medio", medio, "--duracion", str(dur_v),
                       "--anuncio-cada", "1800", *reloj])
    maestra = bytes.fromhex(C.CLAVE_MAESTRA_HEX)
    for nid, cfg in C.NODOS_BASE.items():
        carpeta = C.DATOS / "nodos" / f"N{nid:02d}"
        carpeta.mkdir(parents=True, exist_ok=True)
        lineas = {
            "node_id": nid, "rol": "repetidor" if cfg["rol"] == "relay" else "sensor",
            "altura_sensor_cm": cfg["altura_sensor_cm"] or 0, "intervalo_normal_s": C.INTERVALO_NORMAL_S,
            "intervalo_rapido_s": C.INTERVALO_RAPIDO_S, "hash_gateway": hash_gw,
            "clave_nodo": T.derivar_clave_nodo(maestra, nid).hex(),     # solo su clave derivada
            "escenario": rutas[nid], "medio": medio, "t0_virtual": t0v, "t0_real": f"{t0r:.3f}", "factor": a.factor,
            "sf": C.LORA["sf"], "tiene_trip": int(TRIP.get(nid, False)), "nivel_trip_cm": 110, "semilla": 7, "log_rns": 2,
            "tiene_vibracion": int(cfg["rol"] == "sensor"),     # los dos sensores llevan geófono SM-24
        }
        (carpeta / "nodo.cfg").write_text("".join(f"{k}={v}\n" for k, v in lineas.items()))
        lanzar(f"N{nid:02d}", [str(BIN), str(carpeta)])

    print(f"Red en marcha: {a.horas:g} h virtuales desde {a.desde} UTC a x{a.factor:g} "
          f"(~{dur_v / a.factor / 60:.1f} min reales). Logs en {logs}", flush=True)
    try:
        fin = t0r + dur_v / a.factor + 3
        while time.time() < fin:
            time.sleep(2)
            caidos = [n for n, p in procs if p.poll() is not None and n != "gateway"]
            if caidos:
                print("Proceso detenido inesperadamente:", caidos, flush=True)
                break
            est = C.DATOS / "estado_gateway.json"
            if est.exists():
                e = json.loads(est.read_text())
                t = pd.to_datetime(e["t"], unit="s", utc=True).tz_convert("America/Santiago")
                print(f"  {t:%d-%m %H:%M} · recibidos {e['recibidos']} · rechazados {e['rechazados']} · "
                      f"alertas {e['alertas']}", flush=True)
    finally:
        for nombre, p in reversed(procs):
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
        for nombre, p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
    print("Corrida terminada. Procesando Silver/Gold…", flush=True)
    if a.procesar:
        subprocess.run([sys.executable, "-m", "central.pipeline", "procesar"], cwd=C.RAIZ, env=env, check=False)


if __name__ == "__main__":
    main()
