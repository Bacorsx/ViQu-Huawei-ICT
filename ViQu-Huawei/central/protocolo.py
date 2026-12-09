"""Protocolo del COGRID y acta firmada (encadenada con HMAC, comun/auditoria.py).

ViQu es apoyo a la decisión (Ley 21.364): sugiere pasos al COGRID, no emite órdenes de evacuación. Los pasos y la acción
por estado son contenido del servidor; el visualizador solo los muestra y registra lo que el operador hace."""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone

import config as C

ACCION = {"ROJO": C.ENCUADRE["accion_rojo"], "ROJO_SC": C.ENCUADRE["accion_sin_confirmar"],
          "AMARILLO": C.ENCUADRE["accion_amarillo"], "VERDE": "ninguna; seguimiento de rutina",
          "GRIS": "revisar el enlace del sensor con el equipo técnico"}
PASOS = {
    "ROJO": ["Informar de inmediato al encargado comunal de emergencias (COGRID).",
             "Evaluar la activación del protocolo del Plan Comunal de Emergencia para la quebrada.",
             "Coordinar con SENAPRED la verificación en terreno y, si corresponde, la alerta oficial.",
             "Seguir la previsión del modelo y el registro de alertas hasta que vuelva a normal."],
    "ROJO_SC": ["Verificar el sensor en terreno o por cámara: el nivel saltó sin lluvia, vibración ni otro sensor "
                "que lo respalde.", "Pedir al equipo técnico que revise el equipo y su enlace.",
                "Si se confirma la crecida, seguir los pasos de alerta roja."],
    "AMARILLO": ["El equipo de turno vigila la quebrada y la previsión a 1 h.",
                 "Verificar que los sensores y el enlace estén funcionando.",
                 "Preparar el contacto con el encargado comunal por si pasa a alerta roja."],
    "VERDE": ["No se requiere acción.", "Seguimiento de rutina: revisar la batería y el enlace de los equipos una vez al día."],
    "GRIS": ["Pedir al equipo técnico que revise el enlace del sensor.",
             "Mientras tanto, usar las estaciones oficiales de la cuenca (DGA, DMC)."],
}
# Semáforo ViQu → nomenclatura de alertas de SENAPRED
SENAPRED = {"VERDE": "Sin alerta", "AMARILLO": "Alerta temprana preventiva", "ROJO": "Alerta roja",
            "ROJO_SC": "Alerta roja (sin confirmar)", "GRIS": "Sin dato"}

ACTA = C.DATOS / "acta_cogrid.jsonl"


def _clave_acta() -> bytes:
    """Clave propia del acta, derivada de la maestra (no se confunde con la cadena de alertas ni la de modelos)."""
    return hmac.new(bytes.fromhex(C.CLAVE_MAESTRA_HEX), b"edgeiot-acta-cogrid", hashlib.sha256).digest()


def registrar(accion: str, estado: str, usuario: dict | None, nota: str = "") -> dict:
    """Agrega una línea al acta: no se puede editar ni borrar una línea sin que la verificación lo detecte."""
    from comun import auditoria
    u = usuario or {}
    return auditoria.RegistroFirmado(ACTA, _clave_acta()).agregar({
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "accion": accion, "estado": estado,
        "usuario": u.get("nombre", "—"), "rol": u.get("rol", "—"), "nota": nota.strip()[:500]})


def acta() -> list[dict]:
    try:
        filas = [json.loads(x) for x in ACTA.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return []
    campos = ["ts", "accion", "estado", "usuario", "rol", "nota"]
    return [{k: f.get(k) for k in campos} for f in filas]


def verificar_acta() -> dict:
    from comun import auditoria
    if not ACTA.exists():
        return {"ok": True, "lineas": 0, "error": None}
    return auditoria.verificar(ACTA, _clave_acta())
