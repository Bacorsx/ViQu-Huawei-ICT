"""Usuarios y roles de la app comercial: cada rol entra solo a su área.

  Área «Decisión y presentación»:  cogrid (operador del COGRID), autoridad (jefatura), demo (pantalla de feria),
                                   empresa (cliente privado: solo los sensores de su contrato, config.CLIENTES)
  Área «Monitoreo y análisis»:      tecnico (red y equipos), analista (datos y modelo)

Las claves se guardan en credenciales.json (fuera del repositorio) → "usuarios", con PBKDF2-HMAC-SHA256 (200.000
iteraciones, sal aleatoria de 16 B): nunca la clave en claro. `cliente` deja preparado separar los datos por municipio
(hoy hay un solo cliente).

  python -m comun.usuarios crear <nombre> <rol> [--cliente publico]     # pide la clave sin mostrarla
  python -m comun.usuarios lista
  python -m comun.usuarios crear-todos [--archivo claves.txt]          # uno por rol de ViQu, clave al azar (instalador)
  python -m comun.usuarios nueva-clave <nombre>                        # clave nueva al azar, se muestra una vez

El visualizador exige SIEMPRE usuario y clave: sin usuarios creados nadie entra (salvo la demo de feria, que no usa
servidor). El antiguo «modo prototipo» queda solo para las pruebas (config.SESION_LIBRE).
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import hmac
import json
import secrets
from pathlib import Path

from comun import credenciales

ITERACIONES = 200_000
# Roles del visualizador ViQu (frontend/): jefatura, cogrid, cientifico y analista. Los antiguos de la app Streamlit
# se conservan para leer usuarios ya creados; `ROL_VIQU` los traduce.
ROLES = {
    "jefatura": {"nombre": "Jefatura institucional", "area": "decision"},
    "cientifico": {"nombre": "Científico climatólogo / hidrólogo", "area": "monitoreo"},
    "cogrid": {"nombre": "Operador COGRID", "area": "decision"},
    "autoridad": {"nombre": "Autoridad (jefatura del COGRID)", "area": "decision"},
    "demo": {"nombre": "Pantalla de feria", "area": "decision"},
    "empresa": {"nombre": "Cliente privado (sus quebradas)", "area": "decision"},
    "tecnico": {"nombre": "Técnico de terreno", "area": "monitoreo"},
    "analista": {"nombre": "Analista de datos", "area": "monitoreo"},
    "tesista": {"nombre": "Tesista (aspectos informáticos del sistema)", "area": "monitoreo"},
}
ROL_VIQU = {"autoridad": "jefatura", "demo": "jefatura", "empresa": "jefatura", "tecnico": "analista"}
# Roles del visualizador y vistas que ve cada uno (fuente única: frontend/src/app/rutas.ts → vistasDe() debe
# coincidir; lo revisa pruebas/test_permisos_roles.py). El tesista ve todo, en solo lectura.
ROLES_VIQU = ("jefatura", "cogrid", "cientifico", "analista", "tesista")
VISTAS = ("jefatura", "cogrid", "cientifico", "analista", "tesista", "gestion")
VISTAS_POR_ROL = {
    "jefatura": ("jefatura", "cogrid", "gestion"),
    "cogrid": ("cogrid", "jefatura"),
    "cientifico": ("cientifico",),
    "analista": ("analista",),
    "tesista": VISTAS,
}
# páginas que ve cada rol (claves de la app Streamlit de prototipo_crea; ViQu usa ROLES y ROL_VIQU)
PERMISOS = {
    "jefatura": {"sala", "autoridad"},
    "cientifico": {"datos", "operacion"},
    "cogrid": {"sala", "autoridad", "demo"},
    "autoridad": {"sala", "autoridad"},
    "demo": {"sala", "demo"},
    "empresa": {"sala"},
    "tecnico": {"red", "datos", "operacion"},
    "analista": {"datos", "operacion", "costos"},
}


def hash_clave(clave: str, sal: bytes | None = None) -> dict:
    sal = sal or secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(), sal, ITERACIONES)
    return {"sal": sal.hex(), "hash": h.hex(), "iteraciones": ITERACIONES}


def verificar_clave(clave: str, guardado: dict) -> bool:
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(guardado["sal"]),
                            int(guardado.get("iteraciones", ITERACIONES)))
    return hmac.compare_digest(h.hex(), guardado["hash"])


def _leer(ruta: Path | None = None) -> dict:
    return credenciales._archivo(ruta)


def _escribir(datos: dict, ruta: Path | None = None) -> None:
    (ruta or credenciales.ARCHIVO).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


def usuarios(ruta: Path | None = None) -> dict:
    return _leer(ruta).get("usuarios", {}) or {}


def crear(nombre: str, rol: str, clave: str, cliente: str = "publico", ruta: Path | None = None) -> None:
    if rol not in ROLES:
        raise ValueError(f"rol desconocido: {rol} (roles: {', '.join(ROLES)})")
    if len(clave) < 10:
        raise ValueError("la clave debe tener al menos 10 caracteres")
    datos = _leer(ruta)
    datos.setdefault("usuarios", {})[nombre] = {"rol": rol, "cliente": cliente, **hash_clave(clave)}
    _escribir(datos, ruta)


def clave_al_azar() -> str:
    return secrets.token_urlsafe(12)                     # 16 caracteres, ~96 bits


def crear_todos(ruta: Path | None = None) -> dict[str, str]:
    """Un usuario por rol de ViQu (nombre = rol) con clave al azar, solo para los roles que aún no tienen uno.
    Devuelve {nombre: clave} de los creados: es la única vez que se ven las claves en claro."""
    existentes = {u.get("rol") for u in usuarios(ruta).values()} | set(usuarios(ruta))
    hechos = {}
    for rol in ROLES_VIQU:
        if rol in existentes:
            continue
        clave = clave_al_azar()
        crear(rol, rol, clave, "publico", ruta)
        hechos[rol] = clave
    return hechos


def nueva_clave(nombre: str, ruta: Path | None = None) -> str:
    """Cambia la clave de un usuario existente por una al azar y la devuelve (se muestra una sola vez)."""
    datos = _leer(ruta)
    u = (datos.get("usuarios") or {}).get(nombre)
    if not u:
        raise KeyError(f"no existe el usuario {nombre}")
    clave = clave_al_azar()
    u.update(hash_clave(clave))
    _escribir(datos, ruta)
    return clave


def lista(ruta: Path | None = None) -> list[dict]:
    """Usuarios sin datos secretos: nombre, rol del visualizador y vistas que ve."""
    filas = []
    for n, u in sorted(usuarios(ruta).items()):
        rol = ROL_VIQU.get(u.get("rol"), u.get("rol"))
        filas.append({"nombre": n, "rol": rol, "rol_nombre": ROLES.get(rol, {}).get("nombre", rol),
                      "vistas": list(VISTAS_POR_ROL.get(rol, ()))})
    return filas


def autenticar(nombre: str, clave: str, ruta: Path | None = None) -> dict | None:
    """{"nombre", "rol", "cliente"} si la clave es correcta; None si no (sin decir si falló el usuario o la clave)."""
    u = usuarios(ruta).get(nombre)
    if not u:
        hash_clave(clave)                                   # mismo tiempo de respuesta exista o no el usuario
        return None
    return {"nombre": nombre, "rol": u["rol"], "cliente": u.get("cliente", "publico")} if verificar_clave(clave, u) else None


def ve_sensor(usuario: dict | None, nodo: dict) -> bool:
    """Un cliente privado ve solo sus sensores; los demás roles ven todos (una crecida en la quebrada de un
    privado también es riesgo público para el COGRID)."""
    if not usuario:
        return False
    if usuario.get("rol") != "empresa":
        return True
    return nodo.get("cliente", "publico") == usuario.get("cliente")


def puede(rol: str | None, pagina: str) -> bool:
    return bool(rol) and pagina in PERMISOS.get(rol, set())


def main():
    ap = argparse.ArgumentParser(description="Usuarios de la app (roles por área)")
    sub = ap.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("crear")
    c.add_argument("nombre")
    c.add_argument("rol", choices=list(ROLES))
    c.add_argument("--cliente", default="publico")
    sub.add_parser("lista")
    t = sub.add_parser("crear-todos")
    t.add_argument("--archivo", help="además de mostrarlas, guarda las claves nuevas en este archivo de texto")
    n = sub.add_parser("nueva-clave")
    n.add_argument("nombre")
    a = ap.parse_args()
    if a.orden == "crear":
        clave = getpass.getpass("Clave (mín. 10 caracteres): ")
        crear(a.nombre, a.rol, clave, a.cliente)
        print(f"✓ usuario {a.nombre} ({ROLES[a.rol]['nombre']})")
    elif a.orden == "lista":
        for f in lista():
            print(f"{f['nombre']:<14} {f['rol_nombre']:<44} ve: {', '.join(f['vistas']) or '—'}")
    elif a.orden == "nueva-clave":
        print(f"{a.nombre:<10} {nueva_clave(a.nombre)}")
        print("Anota la clave: no se vuelve a mostrar.")
    else:
        hechos = crear_todos()
        lineas = [f"{n:<10} {k}" for n, k in hechos.items()]
        print("\n".join(lineas))
        if hechos and a.archivo:
            Path(a.archivo).parent.mkdir(parents=True, exist_ok=True)
            Path(a.archivo).write_text(
                "Usuarios de ViQu (usuario  clave). Anótalas en un lugar seguro y BORRA este archivo.\n\n"
                + "\n".join(lineas) + "\n", encoding="utf-8")
            print(f"Claves guardadas también en {a.archivo}: anótalas y borra el archivo.")
        print("Anota estas claves: no se vuelven a mostrar (se guardan cifradas en credenciales.json)."
              if hechos else "Ya existen usuarios para todos los roles de ViQu.")


if __name__ == "__main__":
    main()
