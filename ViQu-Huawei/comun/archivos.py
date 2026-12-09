"""Archivos de estado compartidos entre procesos (datos/vivo/*.json): escritura atómica que aguanta lectores
concurrentes en Windows.

En Windows, `os.replace` falla con PermissionError (WinError 5) si otro proceso tiene abierto el archivo de destino en
ese instante. La app lee terreno.json y central.json cada 2–4 s y los procesos de la corrida leen control.json cada
0,2 s, así que el choque ocurre tarde o temprano. Antes mataba el proceso del terreno (datos/vivo/terreno.log); ahora
se reintenta unos instantes y, si igual no se puede, se deja pasar ese latido sin caerse: el siguiente lo reemplaza.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

INTENTOS = 20
ESPERA_S = 0.025


def escribir_json_atomico(ruta: Path | str, datos: dict) -> bool:
    """Escribe `datos` en `ruta` sin que un lector vea el archivo a medias. Devuelve False si no pudo (no lanza)."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(f"{ruta.stem}.{os.getpid()}.tmp")       # uno por proceso: dos escritores no se pisan el .tmp
    try:
        tmp.write_text(json.dumps(datos, ensure_ascii=False, default=str), encoding="utf-8")
    except OSError:
        return False
    for _ in range(INTENTOS):
        try:
            os.replace(tmp, ruta)
            return True
        except PermissionError:                                   # un lector tiene el destino abierto: esperar
            time.sleep(ESPERA_S)
        except OSError:
            break
    try:
        tmp.unlink()
    except OSError:
        pass
    return False


def _leer_texto(ruta: Path) -> str:
    """Lee el archivo sin impedir que otro proceso lo reemplace mientras tanto. En Windows, `open()` de Python no
    comparte el permiso de borrado (FILE_SHARE_DELETE), así que un lector bloquea el `os.replace` del escritor; aquí
    se abre con CreateFileW compartiendo lectura, escritura y borrado."""
    if os.name != "nt":
        return ruta.read_text(encoding="utf-8")
    import ctypes
    import msvcrt
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                wintypes.DWORD, wintypes.HANDLE]
    GENERIC_READ, COMPARTIR_TODO, OPEN_EXISTING = 0x80000000, 0x1 | 0x2 | 0x4, 3
    h = k32.CreateFileW(str(ruta), GENERIC_READ, COMPARTIR_TODO, None, OPEN_EXISTING, 0, None)
    if h in (None, wintypes.HANDLE(-1).value):
        err = ctypes.get_last_error()
        if err in (2, 3):                                         # no existe el archivo o la carpeta
            raise FileNotFoundError(str(ruta))
        raise OSError(err, f"no se pudo abrir {ruta}")
    fd = msvcrt.open_osfhandle(h, os.O_RDONLY)
    with open(fd, encoding="utf-8") as f:
        return f.read()


def leer_json(ruta: Path | str, intentos: int = 3) -> dict:
    """Lee un JSON de estado; {} si no existe. Reintenta si lo pilla bloqueado o a medio escribir."""
    ruta = Path(ruta)
    for i in range(intentos):
        try:
            return json.loads(_leer_texto(ruta))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            if i + 1 < intentos:
                time.sleep(ESPERA_S)
    return {}
