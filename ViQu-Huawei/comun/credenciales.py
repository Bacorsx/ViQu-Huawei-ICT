"""Claves de acceso a servicios externos, fuera del repositorio.

Dónde se leen (en este orden; gana lo primero que exista):
  1. variables de entorno: DMC_USUARIO, DMC_TOKEN, OPEN_METEO_APIKEY;
  2. credenciales.json en la raíz del prototipo (copia de credenciales.ejemplo.json; está en .gitignore).

Solo la DMC (Dirección Meteorológica de Chile) pide clave entre las fuentes del proyecto. Open-Meteo funciona sin clave; la
apikey es opcional (plan comercial). CEAZA-Met no la pide; la DGA, CR2 y SERNAGEOMIN no tienen descarga con clave.

Las claves nunca se escriben en registros, en /api/... ni en el visor: estado() muestra solo si están configuradas y los
4 últimos caracteres.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import config as C

ARCHIVO = C.RAIZ / "credenciales.json"
PLANTILLA = C.RAIZ / "credenciales.ejemplo.json"
ENTORNO = {"dmc": {"usuario": "DMC_USUARIO", "token": "DMC_TOKEN"}, "open_meteo": {"apikey": "OPEN_METEO_APIKEY"}}
REQUERIDOS = {"dmc": ("usuario", "token"), "open_meteo": ("apikey",)}
DE_EJEMPLO = ("PEGAR_AQUI", "tu-correo@ejemplo.cl")


def _archivo(ruta: Path | None = None) -> dict:
    try:
        return json.loads((ruta or ARCHIVO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _valido(v) -> bool:
    return isinstance(v, str) and v.strip() != "" and not any(x in v for x in DE_EJEMPLO)


def obtener(fuente: str, ruta: Path | None = None) -> dict | None:
    """Claves de una fuente ({campo: valor}) o None si falta alguna."""
    datos = _archivo(ruta).get(fuente, {}) or {}
    out = {}
    for campo in REQUERIDOS[fuente]:
        v = os.environ.get(ENTORNO[fuente][campo]) or datos.get(campo)
        if not _valido(v):
            return None
        out[campo] = v.strip()
    return out


def _oculto(v: str) -> str:
    return "…" + v[-4:] if len(v) > 4 else "…"


def estado(ruta: Path | None = None, con_usuario: bool = False) -> dict:
    """Qué fuentes tienen clave configurada y de dónde sale, sin mostrarla. El usuario (un correo) solo aparece con
    con_usuario=True (terminal); el servidor y el visor nunca lo muestran."""
    out = {}
    for fuente in REQUERIDOS:
        c = obtener(fuente, ruta)
        en_entorno = any(os.environ.get(v) for v in ENTORNO[fuente].values())
        if c is None:
            out[fuente] = {"configurada": False}
        else:
            ultimo = c.get("token") or c.get("apikey") or ""
            out[fuente] = {"configurada": True, "origen": "variables de entorno" if en_entorno else "credenciales.json",
                           "clave": _oculto(ultimo), **({"usuario": c["usuario"]} if con_usuario and "usuario" in c else {})}
    return out


def crear_desde_plantilla() -> bool:
    """Copia la plantilla a credenciales.json si aún no existe. Devuelve True si la creó."""
    if ARCHIVO.exists():
        return False
    ARCHIVO.write_text(PLANTILLA.read_text(encoding="utf-8"), encoding="utf-8")
    return True
