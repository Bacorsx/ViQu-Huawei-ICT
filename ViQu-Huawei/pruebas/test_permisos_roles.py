"""Permisos por rol del visualizador: el tesista ve todo en modo lectura; los demás roles, solo su área.

Se leen los roles exigidos directamente de las dependencias de cada ruta de /api/v1 (lo que de verdad aplica FastAPI).
La matriz de vistas (comun/usuarios.py → VISTAS_POR_ROL) se compara con la del frontend (rutas.ts → vistasDe).
"""
import re
from pathlib import Path

import pytest
from fastapi import HTTPException

from central import api_v1
from central import contrato as K
from comun import usuarios

RUTAS_TS = Path(__file__).resolve().parents[1] / "frontend" / "src" / "app" / "rutas.ts"


def _roles(ruta: str, metodo: str) -> tuple[str, ...]:
    for r in api_v1.r.routes:
        if getattr(r, "path", "").endswith(ruta) and metodo in r.methods:
            for d in r.dependant.dependencies:
                cierre = getattr(d.call, "__closure__", None)
                if d.call.__name__ == "dep" and cierre:
                    return cierre[0].cell_contents
            return ()
    raise AssertionError(f"no existe {metodo} {ruta}")


LECTURA = [("/accesos", "GET"), ("/auditoria", "GET"), ("/trazabilidad", "GET"), ("/tesista/{parte}", "GET"),
           ("/gestion/catalogo", "GET"), ("/gestion/calcular", "POST"), ("/gestion/beneficio", "POST"),
           ("/gestion/escenarios", "GET")]


@pytest.mark.parametrize("ruta,metodo", LECTURA)
def test_tesista_lee_todo(ruta, metodo):
    assert "tesista" in _roles(ruta, metodo)


@pytest.mark.parametrize("ruta,metodo", [("/protocolo/acta", "POST"), ("/gestion/escenarios", "POST")])
def test_tesista_no_registra_ni_guarda(ruta, metodo):
    roles = _roles(ruta, metodo)
    assert roles and "tesista" not in roles


@pytest.mark.parametrize("ruta,metodo", [("/auditoria", "GET"), ("/gestion/catalogo", "GET"), ("/accesos", "GET")])
def test_cogrid_no_entra_a_otras_areas(ruta, metodo):
    with pytest.raises(HTTPException) as e:
        api_v1.exige(*_roles(ruta, metodo))({"rol": "cogrid"})
    assert e.value.status_code == 403


def test_sin_sesion_pide_iniciar():
    with pytest.raises(HTTPException) as e:
        api_v1.exige("analista")(None)
    assert e.value.status_code == 401


@pytest.mark.parametrize("ruta,metodo", [("/gestion/catalogo", "GET"), ("/gestion/calcular", "POST"),
                                         ("/gestion/beneficio", "POST"), ("/gestion/escenarios", "GET")])
def test_gestion_solo_jefatura_y_tesista(ruta, metodo):
    assert set(_roles(ruta, metodo)) == {"jefatura", "tesista"}           # el analista ya no ve Gestión


def test_solo_jefatura_guarda_escenarios():
    assert _roles("/gestion/escenarios", "POST") == ("jefatura",)


def test_matriz_igual_en_servidor_y_frontend():
    """VISTAS_POR_ROL (Python) y MATRIZ en rutas.ts deben decir lo mismo."""
    ts = RUTAS_TS.read_text(encoding="utf-8")
    bloque = re.search(r"const MATRIZ[^{]*\{(.*?)\};", ts, re.S).group(1)
    matriz = {}
    for rol, lista in re.findall(r"(\w+):\s*(\[[^\]]*\]|VISTAS)", bloque):
        matriz[rol] = set(usuarios.VISTAS) if lista == "VISTAS" else set(re.findall(r'"(\w+)"', lista))
    assert matriz == {r: set(v) for r, v in usuarios.VISTAS_POR_ROL.items()}


def test_matriz_pedida():
    V = usuarios.VISTAS_POR_ROL
    assert set(V["jefatura"]) == {"jefatura", "cogrid", "gestion"}
    assert set(V["cogrid"]) == {"cogrid", "jefatura"}
    assert V["cientifico"] == ("cientifico",) and V["analista"] == ("analista",)
    assert set(V["tesista"]) == set(usuarios.VISTAS)


def test_sin_usuarios_nadie_entra(monkeypatch):
    monkeypatch.setattr(api_v1.usuarios, "usuarios", lambda: {})
    monkeypatch.setattr(api_v1.C, "SESION_LIBRE", False)
    with pytest.raises(HTTPException) as e:
        api_v1.sesion(K.SolicitudSesion(rol="tesista"))
    assert e.value.status_code == 409


def test_con_usuarios_el_rol_sin_clave_no_sirve(monkeypatch, tmp_path):
    ruta = tmp_path / "cred.json"
    ruta.write_text("{}", encoding="utf-8")
    claves = usuarios.crear_todos(ruta)
    assert set(claves) == set(usuarios.ROLES_VIQU)
    assert usuarios.crear_todos(ruta) == {}                               # no duplica
    leer, autenticar = usuarios.usuarios, usuarios.autenticar
    monkeypatch.setattr(api_v1.usuarios, "usuarios", lambda r=None: leer(r or ruta))
    monkeypatch.setattr(api_v1.usuarios, "autenticar", lambda u, c, r=None: autenticar(u, c, r or ruta))
    monkeypatch.setattr(api_v1.C, "SESION_LIBRE", True)                  # ni siquiera con la bandera
    with pytest.raises(HTTPException) as e:
        api_v1.sesion(K.SolicitudSesion(rol="tesista"))
    assert e.value.status_code == 401
    s = api_v1.sesion(K.SolicitudSesion(usuario="cogrid", clave=claves["cogrid"], rol="tesista"))
    assert s["rol"] == "cogrid" and not s["prototipo"]                    # el rol lo decide el servidor
    nueva = usuarios.nueva_clave("cogrid", ruta)
    assert usuarios.autenticar("cogrid", claves["cogrid"], ruta) is None
    assert usuarios.autenticar("cogrid", nueva, ruta)["rol"] == "cogrid"
    assert "hash" in usuarios.usuarios(ruta)["cogrid"] and nueva not in ruta.read_text(encoding="utf-8")
