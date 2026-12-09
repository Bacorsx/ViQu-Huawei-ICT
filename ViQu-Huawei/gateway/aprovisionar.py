"""Aprovisionamiento de nodos: registro de equipos nuevos, clave por nodo, hash del gateway y paquete de firmware.

  python -m gateway.aprovisionar                       # imprime las build_flags de cada nodo
  python -m gateway.aprovisionar --zip 4 nodo_04.zip   # paquete de firmware del nodo 4, listo para grabar
  EDGE_CLAVE_MAESTRA=<32 hex> python -m gateway.aprovisionar

La clave maestra vive solo en el gateway. Cada T-Beam recibe únicamente su clave derivada (si se extrae de un nodo
robado, no compromete a los demás) y el hash del destino edgeiot.telemetria del gateway (los nodos solo aceptan ese
gateway). La capa 1 de la app usa estas funciones en «Conectar nodo nuevo»; el paquete con la clave solo se entrega
en este equipo (no por la red local).

Un nodo nuevo queda en datos/nodos_registrados.json (config.NODOS lo suma a los del piloto): desde el próximo
reinicio, el gateway acepta sus tramas y la central lo muestra.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import secrets
import sys
import zipfile
from pathlib import Path

import config as C
from comun import telemetria as T

FIRMWARE = C.RAIZ / "firmware"
DIR_RNS = C.DATOS / "rns_gateway"          # misma identidad que usa gateway/rns_gateway.py
SOLO_PC = {"hal_sim", "radio_virtual"}     # bibliotecas de la simulación en PC: no van al equipo
POSICIONES = ("cabecera", "intermedio", "salida")


# ------------------------------------------------------------------------------------------------ registro
def registrados() -> dict[int, dict]:
    try:
        return {int(k): v for k, v in json.loads(C.NODOS_REGISTRADOS.read_text(encoding="utf-8")).items()}
    except (OSError, ValueError):
        return {}


def siguiente_id() -> int:
    usados = set(C.NODOS_BASE) | set(registrados())
    return next(i for i in range(4, 0xFFFF) if i not in usados)


def validar(n: dict) -> list[str]:
    """Problemas del nodo propuesto (lista vacía = válido)."""
    p = []
    if n.get("rol") not in ("sensor", "relay"):
        p.append("el rol debe ser sensor o repetidor")
    if not str(n.get("nombre", "")).strip():
        p.append("falta el nombre")
    if not (-56.0 <= float(n.get("lat", 0)) <= -17.0 and -76.0 <= float(n.get("lon", 0)) <= -66.0):
        p.append("la posición no está en Chile continental (latitud −17 a −56, longitud −66 a −76)")
    if n.get("rol") == "sensor":
        if not 50 <= int(n.get("altura_sensor_cm") or 0) <= 1000:
            p.append("la altura del radar sobre el lecho debe estar entre 50 y 1000 cm")
        if not str(n.get("quebrada") or "").strip():
            p.append("indica la quebrada que vigila")
    for v in n.get("via", []):
        if v not in C.NODOS:
            p.append(f"el repetidor {v} de la ruta no existe")
    return p


def registrar(n: dict) -> int:
    """Agrega (o actualiza) un nodo nuevo y lo carga en la base. Devuelve su node_id."""
    nid = int(n.get("node_id") or siguiente_id())
    if nid in C.NODOS_BASE:
        raise ValueError(f"N{nid:02d} es un equipo del piloto: no se puede reemplazar")
    problemas = validar(n)
    if problemas:
        raise ValueError("; ".join(problemas))
    nodo = {"nombre": n["nombre"].strip(), "rol": n["rol"], "lat": round(float(n["lat"]), 6),
            "lon": round(float(n["lon"]), 6), "via": [int(v) for v in n.get("via", [])],
            "altura_sensor_cm": int(n["altura_sensor_cm"]) if n["rol"] == "sensor" else None,
            "quebrada": (n.get("quebrada") or "").strip() or None, "placa": n.get("placa", "t-beam-supreme")}
    if n["rol"] == "sensor":
        nodo |= {"posicion": n.get("posicion", "intermedio"), "orden": int(n.get("orden", 0)),
                 "km_cauce": float(n.get("km_cauce", 0.0))}
    todos = registrados() | {nid: nodo}
    C.NODOS_REGISTRADOS.parent.mkdir(parents=True, exist_ok=True)
    C.NODOS_REGISTRADOS.write_text(json.dumps({str(k): v for k, v in sorted(todos.items())}, ensure_ascii=False,
                                              indent=1), encoding="utf-8")
    C.NODOS[nid] = nodo                     # este proceso lo ve de inmediato
    _cargar_en_base()
    return nid


def quitar(nid: int) -> None:
    if nid in C.NODOS_BASE:
        raise ValueError("los equipos del piloto no se quitan")
    todos = registrados()
    todos.pop(nid, None)
    C.NODOS_REGISTRADOS.write_text(json.dumps({str(k): v for k, v in todos.items()}, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    C.NODOS.pop(nid, None)
    try:
        from comun import almacen
        if almacen.disponible():
            almacen.ejecutar("DELETE FROM nodo WHERE node_id = ?", [nid])
    except Exception:                      # noqa: BLE001 — la base es opcional para el registro
        pass


def _cargar_en_base() -> None:
    try:
        from comun import almacen
        if almacen.disponible():
            from central.carga import cargar_nodos
            cargar_nodos()
    except Exception:                      # noqa: BLE001
        pass


# ------------------------------------------------------------------------------------------------ claves
def hash_gateway(crear: bool = True) -> str | None:
    """Hash del destino edgeiot.telemetria del gateway de este equipo (crea su identidad la primera vez)."""
    try:
        import RNS
    except ImportError:
        return None
    ruta = DIR_RNS / "identidad_gateway"
    if ruta.exists():
        ident = RNS.Identity.from_file(str(ruta))
    elif crear:
        DIR_RNS.mkdir(parents=True, exist_ok=True)
        ident = RNS.Identity()
        ident.to_file(str(ruta))
    else:
        return None
    return RNS.Destination.hash(ident, "edgeiot", "telemetria").hex()


def clave_nodo(nid: int) -> str:
    return T.derivar_clave_nodo(bytes.fromhex(C.CLAVE_MAESTRA_HEX), nid).hex()


def flags(nid: int, hash_gw: str, clave: str) -> list[str]:
    n = C.NODOS[nid]
    f = ["${env.build_flags}", "-DBOARD_TBEAM_SUPREME", f"-DNODE_ID={nid}",
         f"-DES_REPETIDOR={int(n['rol'] != 'sensor')}"]
    if n["rol"] == "sensor":
        f.append(f"-DALTURA_SENSOR_CM={int(n['altura_sensor_cm'])}")
    else:
        f += ["-DTIENE_VIBRACION=0", "-DTIENE_POWERTIMER=0"]
    return f + [f"'-DHASH_GATEWAY=\"{hash_gw}\"'", f"'-DCLAVE_NODO=\"{clave}\"'"]


def entorno(nid: int, hash_gw: str, clave: str) -> str:
    """Bloque [env:nodo_NN] de platformio.ini."""
    return (f"; {C.NODOS[nid]['nombre']}\n[env:nodo_{nid:02d}]\nboard = t-beams3-supreme\nbuild_flags =\n\t"
            + "\n\t".join(flags(nid, hash_gw, clave)) + "\n")


def platformio_ini(nid: int, hash_gw: str, clave: str) -> str:
    """platformio.ini completo para un solo nodo: la parte común del proyecto y su entorno, que queda por defecto."""
    base = (FIRMWARE / "platformio.ini").read_text(encoding="utf-8")
    comun = base[: base.index("[env:")].rstrip()
    comun = re.sub(r"(\[platformio\]\n)", rf"\1default_envs = nodo_{nid:02d}\n", comun, count=1)
    return comun + "\n\n; ---------------------------------------------------------------------------\n" + \
        entorno(nid, hash_gw, clave)


def leeme(nid: int, hash_gw: str) -> str:
    n = C.NODOS[nid]
    return f"""Firmware de {n['nombre']} (N{nid:02d}) para LilyGO T-Beam Supreme 915 MHz
=====================================================================

Contiene el código del nodo (src/, lib/, boards/, parches/) y un platformio.ini con SOLO este equipo,
con su identificador, su clave propia y el hash del gateway ya puestos.

Grabar:
  0. Descomprimir en una carpeta de ruta corta (p. ej. C:\fw): Windows limita las rutas a 260 caracteres y las
     bibliotecas que descarga PlatformIO tienen rutas largas.
  1. Instalar PlatformIO (VS Code + extensión PlatformIO, o «pip install platformio»).
  2. Conectar el T-Beam por USB-C (si no aparece el puerto: mantener BOOT y presionar RST).
  3. En esta carpeta:   pio run -t upload
     (la primera vez descarga las bibliotecas; unos minutos con Internet)
  4. Ver que arranca:   pio device monitor      (115200 baudios)
     Debe mostrar el anuncio Reticulum del nodo y, cada {5 if n['rol'] == 'sensor' else 15} min, una trama enviada.
  5. Probar en banco antes de instalar (docs/HARDWARE.md, «Puesta en marcha»).

Gateway que acepta este nodo: {hash_gw}
El gateway debe reiniciarse después de registrar el nodo para cargar su clave.

CUIDADO: este paquete lleva la clave del nodo. No lo envíe por correo ni lo suba a un repositorio; bórrelo después
de grabar el equipo. Si se pierde, registre el nodo de nuevo con otro identificador.
"""


def paquete(nid: int) -> bytes:
    """ZIP con todo lo necesario para grabar el nodo `nid` (incluye su clave: entregar solo en el gateway)."""
    hash_gw = hash_gateway() or "EJECUTAR_EN_EL_GATEWAY"
    clave = clave_nodo(nid)
    buf = io.BytesIO()
    raiz = f"firmware_N{nid:02d}"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for carpeta in ("src", "lib", "boards", "parches"):
            for p in sorted((FIRMWARE / carpeta).rglob("*")):
                rel = p.relative_to(FIRMWARE)
                if p.is_file() and "__pycache__" not in rel.parts and not (carpeta == "lib" and rel.parts[1] in SOLO_PC):
                    z.write(p, f"{raiz}/{rel.as_posix()}")
        z.writestr(f"{raiz}/platformio.ini", platformio_ini(nid, hash_gw, clave))
        z.writestr(f"{raiz}/LEEME.txt", leeme(nid, hash_gw))
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--zip", nargs=2, metavar=("NODO", "ARCHIVO"), help="escribe el paquete de firmware de un nodo")
    a = ap.parse_args()
    if C.usa_clave_de_prueba():
        print("AVISO: se está usando la clave maestra de prueba. Para terreno, generar una con:\n"
              f"  export EDGE_CLAVE_MAESTRA={secrets.token_hex(16)}\n", file=sys.stderr)
    if a.zip:
        Path(a.zip[1]).write_bytes(paquete(int(a.zip[0])))
        print(f"Paquete del nodo {a.zip[0]} en {a.zip[1]}")
        return
    hash_gw = hash_gateway() or "EJECUTAR_EN_EL_GATEWAY"
    for nid in C.NODOS:
        print(entorno(nid, hash_gw, clave_nodo(nid)))


if __name__ == "__main__":
    main()
