"""¿Sigue vivo un proceso? Lo usan los procesos de la corrida en vivo para terminar solos cuando se cierra quien los
lanzó (la ventana de «Abrir app.exe» o la app), así no quedan procesos huérfanos."""
from __future__ import annotations

import os


def vivo(pid: int | None) -> bool:
    if not pid:
        return True
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        codigo = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(codigo))
        k32.CloseHandle(h)
        return bool(ok) and codigo.value == 259                # STILL_ACTIVE
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def creado(pid: int | None) -> int | None:
    """Instante de creación del proceso (número comparable, no una fecha legible); None si no existe.
    Sirve para no confundir un PID reciclado por el sistema con el proceso que lanzamos."""
    if not pid:
        return None
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))
        if not h:
            return None
        tiempos = [wintypes.FILETIME() for _ in range(4)]
        ok = k32.GetProcessTimes(h, *(ctypes.byref(t) for t in tiempos))
        k32.CloseHandle(h)
        if not ok:
            return None
        c = tiempos[0]
        return (c.dwHighDateTime << 32) | c.dwLowDateTime
    try:
        with open(f"/proc/{int(pid)}/stat", encoding="utf-8") as f:
            campos = f.read().rsplit(")", 1)[1].split()
        return int(campos[19])                                  # starttime (campo 22 de proc(5))
    except (OSError, IndexError, ValueError):
        return None


def es_el_mismo(pid: int | None, creado_en: int | None) -> bool:
    """¿El PID sigue siendo el proceso que lanzamos? Sin hora guardada (procesos.json antiguo) solo se mira si vive."""
    if not pid or not vivo(pid):
        return False
    if creado_en is None:
        return True
    return creado(pid) == creado_en
