"""Abrir carpetas, archivos y enlaces con el programa del sistema (Windows, Linux y macOS)."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def abrir(ruta: str | Path) -> bool:
    """Abre la carpeta, el archivo o el enlace (obsidian://, http://). Devuelve False si no hay con qué."""
    ruta = str(ruta)
    if not ruta.split(":", 1)[0] in ("http", "https", "obsidian"):
        Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    try:
        if sys.platform == "win32":
            os.startfile(ruta)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", ruta])
        elif shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", ruta], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            return False
        return True
    except OSError:
        return False


def db_browser() -> list[str] | None:
    """Comando de DB Browser for SQLite si está instalado (portátil del paquete, Windows o Linux)."""
    raiz = Path(__file__).resolve().parents[2]
    for exe in (raiz / "herramientas_externas" / "DB Browser for SQLite" / "DB Browser for SQLite.exe",
                Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "DB Browser for SQLite" / "DB Browser for SQLite.exe",
                Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "DB Browser for SQLite" / "DB Browser for SQLite.exe"):
        if sys.platform == "win32" and exe.exists():
            return [str(exe)]
    for app in sorted((raiz / "herramientas_externas").glob("*.AppImage")):       # paquete Linux sin internet
        return [str(app), "--appimage-extract-and-run"]                          # no necesita FUSE
    for nombre in ("sqlitebrowser", "DB Browser for SQLite"):
        if shutil.which(nombre):
            return [shutil.which(nombre)]
    return None
