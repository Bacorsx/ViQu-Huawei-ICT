"""Construye «Abrir ViQu.exe»: el iniciador (lanzador/iniciador.py) empaquetado como un .exe de Windows.

  python -m lanzador.construir          # deja ViQu\\Abrir ViQu.exe y una copia en la raíz del repositorio

Cómo es el .exe: el lanzador de interfaz gráfica que pip usa para los programas de Python (w64.exe de distlib, el mismo
de .venv\\Scripts\\pip.exe) + la ruta RELATIVA al pythonw.exe de la carpeta + un zip con __main__.py, que abre
lanzador/iniciador.py. Se eligió así porque Smart App Control de Windows bloquea los .exe compilados en el equipo (sin
firma ni reputación), y este lanzador sí se permite. La ventana se puede cambiar sin volver a construir el .exe.
El icono (lanzador/icono.ico, de icono.py) se cambia en los recursos del .exe; con --sin-icono se deja el de pip.
"""
from __future__ import annotations

import argparse
import ctypes
import io
import struct
import zipfile
from ctypes import wintypes
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ICONO = RAIZ / "lanzador" / "icono.ico"
NOMBRE = "Abrir ViQu-Huawei.exe"   # rama ViQu-Huawei: no pisa el «Abrir ViQu.exe» de la versión original
MAIN = '''"""Abre el iniciador de ViQu-Huawei (lanzador/iniciador.py), junto a este .exe o en la carpeta ViQu-Huawei/."""
import os
import sys
from pathlib import Path

exe = Path(sys.argv[0]).resolve()
for raiz in (exe.parent, exe.parent / "ViQu-Huawei"):
    if (raiz / "lanzador" / "iniciador.py").exists():
        break
os.chdir(raiz)
sys.path.insert(0, str(raiz))
from lanzador import iniciador

iniciador.main(sys.argv[1:])
'''
MANIFIESTO = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <assemblyIdentity version="1.0.0.0" name="ViQu.Iniciador" type="win32"/>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">
    <security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security>
  </trustInfo>
</assembly>
'''


def _stub() -> bytes:
    import pip._vendor.distlib as d
    return (Path(d.__file__).parent / "w64.exe").read_bytes()


def _poner_icono(exe: Path, ico: Path) -> None:
    """Reemplaza los recursos del lanzador por el icono y un manifiesto (UpdateResource de Windows)."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.BeginUpdateResourceW.restype = wintypes.HANDLE
    k.BeginUpdateResourceW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL]
    k.UpdateResourceW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, wintypes.WORD, ctypes.c_void_p,
                                  wintypes.DWORD]
    k.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]
    datos = ico.read_bytes()
    _, _, n = struct.unpack_from("<HHH", datos, 0)
    grupo = struct.pack("<HHH", 0, 1, n)
    h = k.BeginUpdateResourceW(str(exe), True)
    if not h:
        raise ctypes.WinError(ctypes.get_last_error())
    for i in range(n):
        w, al, colores, res, planos, bits, largo, desde = struct.unpack_from("<BBBBHHII", datos, 6 + 16 * i)
        img = datos[desde:desde + largo]
        if not k.UpdateResourceW(h, 3, i + 1, 0, img, len(img)):          # RT_ICON
            raise ctypes.WinError(ctypes.get_last_error())
        grupo += struct.pack("<BBBBHHIH", w, al, colores, res, planos, bits, largo, i + 1)
    if not k.UpdateResourceW(h, 14, 1, 0, grupo, len(grupo)):              # RT_GROUP_ICON
        raise ctypes.WinError(ctypes.get_last_error())
    if not k.UpdateResourceW(h, 24, 1, 1033, MANIFIESTO, len(MANIFIESTO)):  # RT_MANIFEST
        raise ctypes.WinError(ctypes.get_last_error())
    if not k.EndUpdateResourceW(h, False):
        raise ctypes.WinError(ctypes.get_last_error())


def construir(destino: Path, python_relativo: str, icono: bool = True) -> Path:
    destino.write_bytes(_stub())
    if icono and ICONO.exists():
        _poner_icono(destino, ICONO)
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        f.writestr("__main__.py", MAIN)
    with destino.open("ab") as f:
        f.write(b"#!" + python_relativo.encode() + b"\r\n" + z.getvalue())
    return destino


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sin-icono", action="store_true")
    a = ap.parse_args()
    print(construir(RAIZ / NOMBRE, r".venv\Scripts\pythonw.exe", not a.sin_icono))
    if (RAIZ.parent / ".git").exists():
        print(construir(RAIZ.parent / NOMBRE, rf"{RAIZ.name}\.venv\Scripts\pythonw.exe", not a.sin_icono))


if __name__ == "__main__":
    main()
