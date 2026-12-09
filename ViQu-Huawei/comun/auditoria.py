"""Registro de auditoría encadenado con HMAC-SHA256 (Ley 21.459 y Ley 21.663; diagnóstico p. 14).

Cada línea del registro (JSONL) lleva `hmac_prev` (el HMAC de la línea anterior) y `hmac`:

    hmac = HMAC-SHA256(K_auditoria, hmac_prev ‖ JSON canónico del registro sin los campos hmac)

con K_auditoria = HMAC-SHA256(K_maestra, "edgeiot-auditoria"). Alterar, borrar o reordenar una línea rompe la cadena
desde ese punto, y sin la clave maestra del gateway no se puede recalcular. Un SHA-256 simple (lo que proponía el
informe) no basta: cualquiera puede recalcularlo después de alterar el archivo.

    python -m comun.auditoria verificar datos/alertas_en_vivo.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import threading
from pathlib import Path

import config as C

GENESIS = "0" * 64


def clave_auditoria(maestra_hex: str | None = None) -> bytes:
    maestra = bytes.fromhex(maestra_hex or C.CLAVE_MAESTRA_HEX)
    return hmac.new(maestra, b"edgeiot-auditoria", hashlib.sha256).digest()


def _canonico(reg: dict) -> bytes:
    cuerpo = {k: v for k, v in reg.items() if k not in ("hmac", "hmac_prev")}
    return json.dumps(cuerpo, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode()


def _firmar(clave: bytes, prev: str, reg: dict) -> str:
    return hmac.new(clave, prev.encode() + _canonico(reg), hashlib.sha256).hexdigest()


class RegistroFirmado:
    """Agrega registros a un JSONL encadenado. Retoma la cadena si el archivo ya existe."""

    def __init__(self, ruta: Path, clave: bytes | None = None):
        self.ruta = Path(ruta)
        self.clave = clave or clave_auditoria()
        self.lock = threading.Lock()
        self.ultimo = GENESIS
        if self.ruta.exists():
            for linea in self.ruta.read_text(encoding="utf-8").splitlines():
                if linea.strip():
                    self.ultimo = json.loads(linea).get("hmac", self.ultimo)

    def agregar(self, reg: dict) -> dict:
        with self.lock:
            firmado = {**reg, "hmac_prev": self.ultimo}
            firmado["hmac"] = _firmar(self.clave, self.ultimo, firmado)
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            with open(self.ruta, "a", encoding="utf-8") as f:
                f.write(json.dumps(firmado, ensure_ascii=False, default=str) + "\n")
            self.ultimo = firmado["hmac"]
            return firmado


def verificar(ruta: Path, clave: bytes | None = None) -> dict:
    """{"ok": bool, "lineas": n, "error": None | "línea k: motivo"}."""
    clave = clave or clave_auditoria()
    prev, n = GENESIS, 0
    for n, linea in enumerate(Path(ruta).read_text(encoding="utf-8").splitlines(), 1):
        if not linea.strip():
            continue
        try:
            reg = json.loads(linea)
        except ValueError:
            return {"ok": False, "lineas": n, "error": f"línea {n}: no es JSON"}
        if reg.get("hmac_prev") != prev:
            return {"ok": False, "lineas": n, "error": f"línea {n}: la cadena se corta (falta, sobra o se reordenó una línea)"}
        if not hmac.compare_digest(_firmar(clave, prev, reg), reg.get("hmac", "")):
            return {"ok": False, "lineas": n, "error": f"línea {n}: HMAC inválido (registro alterado)"}
        prev = reg["hmac"]
    return {"ok": True, "lineas": n, "error": None}


def main():
    ap = argparse.ArgumentParser(description="Verifica un registro de auditoría encadenado con HMAC")
    ap.add_argument("accion", choices=["verificar"])
    ap.add_argument("archivo", type=Path)
    a = ap.parse_args()
    r = verificar(a.archivo)
    print(("OK" if r["ok"] else "FALLA") + f": {r['lineas']} líneas" + (f" · {r['error']}" if r["error"] else ""))
    raise SystemExit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
