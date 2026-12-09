"""Servidor Medallón de ViQu como servicio del equipo: vive aparte del iniciador.

  python -m lanzador.servicio iniciar     # levanta uvicorn en 127.0.0.1:8000 (o el primer puerto libre) y vuelve
  python -m lanzador.servicio estado
  python -m lanzador.servicio detener     # apaga el servidor y la simulación

Antes el servidor era hijo de la ventana del iniciador: al cerrarla se apagaba y los visualizadores abiertos se
quedaban sin datos. Ahora corre desacoplado (en Windows, DETACHED_PROCESS) y su PID y hora de creación quedan en
datos/servicio.json (así nunca se mata un PID reciclado). La simulación se lanza con el servicio como «padre».

Seguridad: escucha SOLO en 127.0.0.1. El acceso desde otros equipos entra por un túnel saliente (lanzador/tunel.py)
o por el despliegue en la nube; nunca se abre un puerto de entrada.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import config as C  # noqa: E402
from comun import archivos, proceso  # noqa: E402

ARCHIVO = C.DATOS / "servicio.json"
LOG = C.DATOS / "servicio.log"
HOST = "127.0.0.1"


def _python() -> str:
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return str(exe)


def _libre(desde: int = 8000) -> int:
    for p in range(desde, desde + 40):
        with socket.socket() as s:
            if s.connect_ex((HOST, p)) != 0:
                return p
    raise RuntimeError("No hay puertos libres entre 8000 y 8039")


def _responde(url: str) -> bool:
    try:
        with urllib.request.urlopen(url + "/viqu.svg", timeout=1.5) as r:
            return r.status == 200
    except Exception:                                              # noqa: BLE001
        return False


def estado() -> dict:
    d = archivos.leer_json(ARCHIVO) if ARCHIVO.exists() else {}
    vivo = bool(d.get("pid")) and proceso.es_el_mismo(d.get("pid"), d.get("creado"))
    url = d.get("url") if vivo else None
    return {"vivo": vivo and bool(url) and _responde(url), "proceso": vivo, "pid": d.get("pid") if vivo else None,
            "url": url, "puerto": d.get("puerto") if vivo else None, "desde": d.get("desde") if vivo else None}


def iniciar(puerto: int = 8000, esperar_s: float = 25) -> dict:
    e = estado()
    if e["vivo"]:
        return e
    if e["proceso"]:                                               # proceso colgado: se reemplaza
        detener()
    puerto = _libre(puerto)
    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    log = open(LOG, "a", encoding="utf-8")
    log.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} · iniciar en {HOST}:{puerto}\n")
    log.flush()
    p = subprocess.Popen([_python(), "-m", "uvicorn", "central.api:app", "--host", HOST, "--port", str(puerto),
                          "--log-level", "warning", "--proxy-headers", "--forwarded-allow-ips", "127.0.0.1"],
                         cwd=RAIZ, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         env=dict(os.environ, PYTHONIOENCODING="utf-8"), creationflags=flags,
                         start_new_session=os.name != "nt", close_fds=True)
    log.close()
    url = f"http://{HOST}:{puerto}"
    archivos.escribir_json_atomico(ARCHIVO, {"pid": p.pid, "creado": proceso.creado(p.pid), "puerto": puerto,
                                             "url": url, "desde": time.strftime("%Y-%m-%dT%H:%M:%S")})
    fin = time.time() + esperar_s
    while time.time() < fin:
        if p.poll() is not None:
            raise RuntimeError("El servidor se cerró al iniciar: revisa datos/servicio.log")
        if _responde(url):
            return estado()
        time.sleep(0.25)
    raise RuntimeError(f"El servidor no respondió en {esperar_s:.0f} s (datos/servicio.log)")


def detener(con_simulacion: bool = True) -> None:
    if con_simulacion:
        try:
            from simulacion import control
            if control.estado()["activa"]:
                control.detener()
        except Exception:                                          # noqa: BLE001
            pass
    d = archivos.leer_json(ARCHIVO) if ARCHIVO.exists() else {}
    if d.get("pid") and proceso.es_el_mismo(d.get("pid"), d.get("creado")):
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(d["pid"]), "/T", "/F"], capture_output=True)
        else:
            try:
                os.kill(int(d["pid"]), 15)
            except OSError:
                pass
    archivos.escribir_json_atomico(ARCHIVO, {})


def main(argv: list[str] | None = None) -> int:
    orden = (argv or sys.argv[1:] or ["estado"])[0]
    if orden == "iniciar":
        print(json.dumps(iniciar(), ensure_ascii=False))
    elif orden == "detener":
        detener()
        print("detenido")
    else:
        print(json.dumps(estado(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
