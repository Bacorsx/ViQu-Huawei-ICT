"""Caché compartida opcional: Redis (Huawei Cloud DCS for Redis) si VIQU_REDIS_URL está definida; si no, nada.

Para qué: en la nube la central puede correr en más de un proceso o contenedor (y reiniciarse). Lo que antes vivía
solo en archivos de datos/ (la instantánea del gateway, las consultas a fuentes externas) queda además en Redis, con
vencimiento, para que todos los procesos vean lo mismo. Los archivos siguen siendo la fuente de respaldo: si Redis no
está configurado o se cae, ViQu funciona igual que antes (nunca frena la recepción ni la capa crítica).

    VIQU_REDIS_URL=redis://:clave@<host-dcs>:6379/0        (la clave nunca va en config.py ni en git)
"""
from __future__ import annotations

import json
import os

PREFIJO = "viqu:"
_cliente = None
_probado = False


def cliente():
    """Cliente Redis o None (sin URL, sin la librería «redis» o sin conexión)."""
    global _cliente, _probado
    if _probado:
        return _cliente
    _probado = True
    url = os.environ.get("VIQU_REDIS_URL", "")
    if not url:
        return None
    try:
        import redis                                            # noqa: PLC0415 — dependencia opcional
        c = redis.Redis.from_url(url, socket_timeout=1.0, socket_connect_timeout=1.0, decode_responses=True)
        c.ping()
        _cliente = c
    except Exception:                                           # noqa: BLE001 — sin Redis se sigue con archivos
        _cliente = None
    return _cliente


def usar(c) -> None:
    """Fija el cliente (pruebas, o uno ya creado). None lo desactiva."""
    global _cliente, _probado
    _cliente, _probado = c, True


def poner(clave: str, valor: dict, ttl_s: float | None = None) -> bool:
    c = cliente()
    if c is None:
        return False
    try:
        c.set(PREFIJO + clave, json.dumps(valor, ensure_ascii=False, default=str), ex=int(ttl_s) if ttl_s else None)
        return True
    except Exception:                                           # noqa: BLE001
        return False


def leer(clave: str) -> dict | None:
    c = cliente()
    if c is None:
        return None
    try:
        v = c.get(PREFIJO + clave)
        return json.loads(v) if v else None
    except Exception:                                           # noqa: BLE001
        return None


def estado() -> dict:
    """Para el monitoreo: si la caché compartida está activa."""
    return {"redis": cliente() is not None, "configurado": bool(os.environ.get("VIQU_REDIS_URL"))}
