"""Publicación de ViQu en Internet SIN abrir puertos: túnel con nombre de Cloudflare + Cloudflare Access.

  python -m lanzador.tunel estado          # ¿está configurado? (cuenta, túnel, dominio, política de acceso)
  python -m lanzador.tunel plantilla       # escribe datos/tunel/config.yml a partir de credenciales.json
  python -m lanzador.tunel iniciar         # solo si todo está configurado (ver docs/PUBLICACION.md)

Cómo funciona: cloudflared abre una conexión SALIENTE desde este equipo hacia Cloudflare; las solicitudes de
Internet llegan por esa conexión y se reenvían a http://127.0.0.1:8000. No se abre ningún puerto de entrada.
Antes de llegar a ViQu, Cloudflare Access pide el ingreso (correo autorizado con código de un solo uso) y además ViQu
exige su propio usuario y clave a toda solicitud remota (central/seguridad.py).

El túnel rápido (trycloudflare) NO se usa: publica una URL sin ningún control de acceso.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import config as C  # noqa: E402

CARPETA = C.DATOS / "tunel"
CONFIG = CARPETA / "config.yml"


def _cred() -> dict:
    try:
        return json.loads((RAIZ / "credenciales.json").read_text(encoding="utf-8-sig")).get("publicacion", {})
    except (OSError, ValueError):
        return {}


def estado() -> dict:
    p = _cred()
    exe = shutil.which("cloudflared") or next((x for x in (r"C:\Program Files (x86)\cloudflared\cloudflared.exe",
                                                           r"C:\Program Files\cloudflared\cloudflared.exe")
                                               if Path(x).exists()), None)
    cert = Path.home() / ".cloudflared" / "cert.pem"
    falta = []
    if not exe:
        falta.append("instalar cloudflared")
    if not cert.exists():
        falta.append("iniciar sesión en Cloudflare (cloudflared tunnel login)")
    if not p.get("tunel_id") or not p.get("credenciales_tunel"):
        falta.append("crear el túnel con nombre (cloudflared tunnel create viqu) y anotarlo en credenciales.json")
    if not p.get("dominio"):
        falta.append("dominio administrado en Cloudflare (credenciales.json → publicacion.dominio)")
    if not p.get("access_configurado"):
        falta.append("política de Cloudflare Access con los correos autorizados (publicacion.access_configurado)")
    return {"listo": not falta, "falta": falta, "cloudflared": exe, "dominio": p.get("dominio"),
            "explicacion": "ViQu solo se publica por un túnel con nombre y Cloudflare Access: así no se abre ningún "
                           "puerto y nadie llega a la app sin un correo autorizado y un usuario de ViQu."}


def plantilla() -> Path:
    p = _cred()
    CARPETA.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(
        f"# Generado por lanzador/tunel.py · docs/PUBLICACION.md\n"
        f"tunnel: {p.get('tunel_id', 'ID_DEL_TUNEL')}\n"
        f"credentials-file: {p.get('credenciales_tunel', 'RUTA/AL/ID_DEL_TUNEL.json')}\n"
        f"ingress:\n"
        f"  - hostname: {p.get('dominio', 'viqu.tudominio.cl')}\n"
        f"    service: http://127.0.0.1:8000\n"
        f"    originRequest:\n"
        f"      httpHostHeader: 127.0.0.1\n"
        f"  - service: http_status:404\n", encoding="utf-8")
    return CONFIG


def iniciar() -> subprocess.Popen:
    e = estado()
    if not e["listo"]:
        raise RuntimeError("El túnel no está listo: " + "; ".join(e["falta"]))
    plantilla()
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    return subprocess.Popen([e["cloudflared"], "tunnel", "--config", str(CONFIG), "run"], creationflags=flags,
                            stdout=open(CARPETA / "tunel.log", "a", encoding="utf-8"), stderr=subprocess.STDOUT)


if __name__ == "__main__":
    orden = (sys.argv[1:] or ["estado"])[0]
    if orden == "plantilla":
        print(plantilla())
    elif orden == "iniciar":
        print("túnel iniciado, pid", iniciar().pid)
    else:
        print(json.dumps(estado(), ensure_ascii=False, indent=1))
