"""Claves de la API pública de datos de ViQu (/api/datos/v1), una por institución o sistema consumidor.

  python -m comun.claves crear "Municipalidad de La Serena" --limite 120     # muestra la clave UNA sola vez
  python -m comun.claves listar
  python -m comun.claves revocar <id>

Se guarda solo el SHA-256 de cada clave (datos/claves_api.json, fuera de git): si alguien copia el archivo no obtiene
las claves. Cada clave tiene un límite de consultas por minuto. Sin clave, la API pública entrega solo lo mínimo
(estaciones y estado) con un límite bajo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import threading
import time
from pathlib import Path

import config as C

ARCHIVO = C.DATOS / "claves_api.json"
SIN_CLAVE_POR_MIN = 20
_lock = threading.Lock()


def _hash(clave: str) -> str:
    return hashlib.sha256(clave.encode("utf-8")).hexdigest()


def _leer(ruta: Path | None = None) -> dict:
    try:
        return json.loads((ruta or ARCHIVO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _escribir(d: dict, ruta: Path | None = None) -> None:
    from comun.archivos import escribir_json_atomico
    escribir_json_atomico(ruta or ARCHIVO, d)


def crear(nombre: str, limite_min: int = 60, ruta: Path | None = None) -> tuple[str, str]:
    """Devuelve (id, clave). La clave en claro no se guarda."""
    with _lock:
        d = _leer(ruta)
        cid = secrets.token_hex(4)
        clave = f"viqu_{cid}_{secrets.token_urlsafe(24)}"
        d[cid] = {"nombre": nombre[:80], "hash": _hash(clave), "limite_min": int(limite_min),
                  "creada": time.strftime("%Y-%m-%dT%H:%M:%S"), "revocada": None}
        _escribir(d, ruta)
    return cid, clave


def revocar(cid: str, ruta: Path | None = None) -> bool:
    with _lock:
        d = _leer(ruta)
        if cid not in d:
            return False
        d[cid]["revocada"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _escribir(d, ruta)
    return True


def validar(clave: str | None, ruta: Path | None = None) -> dict | None:
    """{id, nombre, limite_min} si la clave existe y no está revocada; si no, None."""
    if not clave or not clave.startswith("viqu_"):
        return None
    h = _hash(clave)
    for cid, v in _leer(ruta).items():
        if not v.get("revocada") and secrets.compare_digest(v["hash"], h):
            return {"id": cid, "nombre": v["nombre"], "limite_min": v["limite_min"]}
    return None


def listar(ruta: Path | None = None) -> list[dict]:
    return [{"id": k, **{c: v.get(c) for c in ("nombre", "limite_min", "creada", "revocada")}}
            for k, v in _leer(ruta).items()]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("crear")
    c.add_argument("nombre")
    c.add_argument("--limite", type=int, default=60, help="consultas por minuto")
    sub.add_parser("listar")
    r = sub.add_parser("revocar")
    r.add_argument("id")
    a = ap.parse_args()
    if a.orden == "crear":
        cid, clave = crear(a.nombre, a.limite)
        print(f"id {cid} · clave (guárdala, no se vuelve a mostrar):\n{clave}")
    elif a.orden == "listar":
        for x in listar():
            print(f"{x['id']}  {x['nombre']:<40} {x['limite_min']:>4}/min  creada {x['creada']}"
                  + (f"  REVOCADA {x['revocada']}" if x["revocada"] else ""))
    else:
        print("revocada" if revocar(a.id) else "no existe")


if __name__ == "__main__":
    main()
