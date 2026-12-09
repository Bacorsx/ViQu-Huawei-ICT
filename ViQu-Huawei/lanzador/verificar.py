"""Revisión previa del instalador: comprueba que no falte nada antes de instalar o de abrir la app.

La llaman los instaladores (Instalar.cmd en Windows, instalar.sh en Linux) después de preparar Python y antes de
lanzador/instalar.py. Por cada requisito dice ✓ (está), · (lo hará el paso siguiente), ⚠ (aviso: la app funciona,
pero algo no va a estar disponible) o ✗ (falta: hay que resolverlo antes). En cada falta deja el ENLACE DIRECTO para
descargar lo que falta y vuelve a intentarlo con el instalador.

  python -m lanzador.verificar           # revisión completa (código 1 si falta algo)
  python -m lanzador.verificar --json    # lo mismo, en JSON
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import shutil
import socket
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
WINDOWS = os.name == "nt"
ESPACIO_MIN_GB = 2.0

# librería (módulo que se importa) → para qué sirve
LIBRERIAS = {
    "psycopg": "conexión con PostgreSQL", "pandas": "tablas", "numpy": "cálculo", "scipy": "estadística",
    "sklearn": "modelo (scikit-learn)", "xgboost": "modelo de predicción", "shap": "explicación de la predicción",
    "pyarrow": "archivos Parquet del gateway", "webview": "ventana del iniciador (pywebview)",
    "openpyxl": "descargar en Excel", "cryptography": "cifrado y mTLS", "RNS": "Reticulum (red LoRa)",
    "fastapi": "API de la central", "uvicorn": "servidor de la API",
}
ENLACES = {
    "python": ("https://www.python.org/downloads/windows/" if WINDOWS else "https://www.python.org/downloads/source/"),
    "postgresql": ("https://www.enterprisedb.com/downloads/postgres-postgresql-downloads" if WINDOWS
                   else "https://www.postgresql.org/download/linux/"),
    "winget": "https://apps.microsoft.com/detail/9NBLGGH4NNS1",
    "uv": "https://docs.astral.sh/uv/getting-started/installation/",
    "repositorio": "README.md (raíz del repositorio): descargar el repositorio completo, con la carpeta paquete/",
    "ceaza": "https://www.ceazamet.cl",
    "pypi": "https://pypi.org",
}


def _r(estado: str, que: str, detalle: str, enlace: str | None = None, como: str | None = None) -> dict:
    return {"estado": estado, "que": que, "detalle": detalle, "enlace": enlace, "como": como}


def _url_ok(url: str, timeout: float = 8) -> bool:
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "edgeiot-tesis-inacap/1.0"})
        with urllib.request.urlopen(req, timeout=timeout):
            return True
    except Exception:                                        # noqa: BLE001
        try:                                                 # algunos servidores no aceptan HEAD
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edgeiot-tesis-inacap/1.0"}),
                                        timeout=timeout):
                return True
        except Exception:                                    # noqa: BLE001
            return False


def _puerto(host: str, puerto: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex((host, puerto)) == 0


def python() -> dict:
    v = sys.version_info
    if v >= (3, 12):
        return _r("ok", "Python", f"{v.major}.{v.minor}.{v.micro} en {sys.executable}")
    return _r("falla", "Python", f"{v.major}.{v.minor}: se necesita 3.12 o superior", ENLACES["python"],
              "Instala Python 3.12 o superior y vuelve a ejecutar el instalador.")


def librerias() -> dict:
    faltan = []
    for mod, para in LIBRERIAS.items():
        try:
            importlib.import_module(mod)
        except Exception as e:                               # noqa: BLE001 — ImportError o DLL bloqueada
            faltan.append(f"{mod} ({para}): {type(e).__name__}")
    if not faltan:
        return _r("ok", "Librerías de Python", f"las {len(LIBRERIAS)} que usa la app")
    return _r("falla", "Librerías de Python", "faltan o no cargan: " + "; ".join(faltan), ENLACES["pypi"],
              "Vuelve a ejecutar el instalador: instala requirements.txt desde Internet. En Windows, si una DLL está "
              "bloqueada por Smart App Control, reintenta.")


def internet() -> dict:
    if _url_ok("https://pypi.org/simple/pip/"):
        return _r("ok", "Internet", "pypi.org responde (descarga de librerías)")
    return _r("aviso", "Internet", "no se llega a pypi.org: solo hace falta la primera vez (o al actualizar)",
              ENLACES["pypi"], "Revisa la conexión o el proxy y vuelve a ejecutar el instalador.")


def ceaza() -> dict:
    if _url_ok("http://www.ceazamet.cl/ws/pop_ws.php?fn=GetListaEstaciones&p_cod=ceazamet", timeout=15):
        return _r("ok", "CEAZA-Met", "el servicio responde (modo 1:1 con la realidad)")
    return _r("aviso", "CEAZA-Met", "el servicio no responde: el modo 1:1 seguirá con la última lectura; el resto de "
              "la app funciona", ENLACES["ceaza"])


def espacio() -> dict:
    libre = shutil.disk_usage(RAIZ).free / 2 ** 30
    if WINDOWS and os.environ.get("LOCALAPPDATA"):
        libre = min(libre, shutil.disk_usage(os.environ["LOCALAPPDATA"]).free / 2 ** 30)
    if libre >= ESPACIO_MIN_GB:
        return _r("ok", "Espacio en disco", f"{libre:.1f} GB libres")
    return _r("falla", "Espacio en disco", f"{libre:.1f} GB libres; se necesitan {ESPACIO_MIN_GB:.0f} GB",
              como="Libera espacio y vuelve a ejecutar el instalador.")


def escritura() -> dict:
    prueba = RAIZ / ".prueba_escritura"
    try:
        prueba.write_text("ok", encoding="utf-8")
        prueba.unlink()
        return _r("ok", "Permiso de escritura", str(RAIZ))
    except OSError as e:
        return _r("falla", "Permiso de escritura", f"no se puede escribir en {RAIZ}: {e}",
                  como="Descomprime el proyecto en una carpeta tuya (por ejemplo Documentos) y vuelve a intentarlo.")


def postgres() -> dict:
    if _puerto("127.0.0.1", 5432):
        return _r("ok", "PostgreSQL", "responde en 127.0.0.1:5432")
    if WINDOWS:
        from lanzador.instalar import buscar_servicio, SERVICIO
        if buscar_servicio(SERVICIO):
            return _r("info", "PostgreSQL", "instalado pero detenido: el paso siguiente lo inicia")
        if shutil.which("winget"):
            return _r("info", "PostgreSQL", "no está: el paso siguiente lo instala con winget (pide permiso de "
                      "administrador una vez)")
        return _r("falla", "PostgreSQL", "no está y falta winget para instalarlo solo", ENLACES["postgresql"],
                  "Instala PostgreSQL 17 desde el enlace (o instala winget: "
                  f"{ENLACES['winget']}) y vuelve a ejecutar «Instalar ViQu-Huawei.cmd».")
    if shutil.which("psql") or shutil.which("pg_ctlcluster"):
        return _r("info", "PostgreSQL", "instalado pero detenido: el paso siguiente lo inicia (con sudo)")
    gestor = next((g for g in ("apt-get", "dnf", "zypper", "pacman") if shutil.which(g)), None)
    if gestor and (os.geteuid() == 0 or shutil.which("sudo")):
        return _r("info", "PostgreSQL", f"no está: el paso siguiente lo instala con {gestor} (pide la clave con sudo)")
    return _r("falla", "PostgreSQL", "no está y no se puede instalar solo (falta un gestor de paquetes o sudo)",
              ENLACES["postgresql"], "Instala PostgreSQL 13 o superior y vuelve a ejecutar ./instalar_huawei.sh.")


def paquete() -> dict:
    try:
        m = json.loads((RAIZ / "paquete" / "manifiesto.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _r("falla", "Datos y modelo entrenado", "falta paquete/manifiesto.json", ENLACES["repositorio"],
                  "Vuelve a descargar el repositorio completo (rama ViQu-Huawei-competencia) y ejecuta el instalador.")
    partes = [RAIZ / "paquete" / "base" / p for p in m["base"]["partes"]]
    faltan = [p.name for p in partes if not p.exists()]
    modelos = [RAIZ / "paquete" / "modelos" / f"modelo_{h}min.pkl" for h in m.get("modelo", {}).get("horizontes_min", [])]
    faltan += [p.name for p in modelos if not p.exists()]
    borde = RAIZ / "paquete" / "datos" / "modelos" / "borde"            # modelo de borde (MindSpore / numpy)
    faltan += [n for n in ("borde.npz", "metricas.json") if not (borde / n).exists()]
    if faltan:
        return _r("falla", "Datos y modelo entrenado", "faltan: " + ", ".join(faltan), ENLACES["repositorio"],
                  "Vuelve a descargar el repositorio completo y ejecuta el instalador.")
    h = hashlib.sha256()
    for p in partes:
        h.update(p.read_bytes())
    if h.hexdigest() != m["base"]["sha256"]:
        return _r("falla", "Datos y modelo entrenado", "el paquete está dañado (sha256 distinto)", ENLACES["repositorio"],
                  "Vuelve a descargar el repositorio completo.")
    return _r("ok", "Datos y modelo entrenado", f"paquete del {m.get('creado', '?')[:10]}, {m['base']['mb']} MB, "
              f"{len(modelos)} modelos + modelo de borde")


def puerto_app() -> dict:
    if _puerto("127.0.0.1", 8000):
        return _r("aviso", "Puerto del servidor ViQu (8000)", "ocupado: quizás ViQu ya está abierto. Si no, el iniciador "
                  "usa el siguiente puerto libre")
    return _r("ok", "Puerto del servidor ViQu (8000)", "libre")


def puertos_locales() -> dict:
    """ViQu no abre puertos hacia afuera: el servidor (8000) y PostgreSQL (5432) deben escuchar SOLO en este equipo.
    Lo que llega de Internet entra por un túnel saliente (lanzador/tunel.py), nunca por un puerto abierto."""
    expuestos = []
    try:
        if WINDOWS:
            import subprocess
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "Get-NetTCPConnection -State Listen -LocalPort 8000,5432 -ErrorAction SilentlyContinue | "
                                "ForEach-Object { $_.LocalAddress + ' ' + $_.LocalPort }"],
                               capture_output=True, text=True, timeout=20)
            filas = [x.split() for x in r.stdout.splitlines() if x.strip()]
        else:
            import subprocess
            r = subprocess.run(["ss", "-ltnH"], capture_output=True, text=True, timeout=10)
            filas = [[c.rsplit(":", 1)[0].strip("[]"), c.rsplit(":", 1)[1]] for c in
                     (x.split()[3] for x in r.stdout.splitlines() if x.strip()) if c.endswith((":8000", ":5432"))]
        expuestos = [f"{d}:{pt}" for d, pt in filas if d not in ("127.0.0.1", "::1", "localhost")]
    except Exception as e:                                       # noqa: BLE001
        return _r("aviso", "Puertos de ViQu solo en este equipo", f"no se pudo revisar: {e}")
    if expuestos:
        return _r("falla", "Puertos de ViQu solo en este equipo", "escuchan hacia la red: " + ", ".join(expuestos), None,
                  "PostgreSQL: listen_addresses = 'localhost' en postgresql.conf y reiniciar el servicio. Servidor: "
                  "abrirlo con lanzador/servicio.py (solo 127.0.0.1).")
    return _r("ok", "Puertos de ViQu solo en este equipo", "8000 y 5432 solo en 127.0.0.1 / ::1")


def visualizador() -> dict:
    """El build del visualizador (frontend/dist) viene en el repositorio: no hace falta Node para usar ViQu."""
    dist = Path(__file__).resolve().parents[1] / "frontend" / "dist" / "index.html"
    if dist.exists():
        return _r("ok", "Visualizador compilado", "frontend/dist listo")
    return _r("falla", "Visualizador compilado", "falta frontend/dist", None,
              "Descarga el repositorio completo o compílalo: cd frontend && npm install && npm run build")


REVISIONES = [visualizador, puertos_locales, python, librerias, espacio, escritura, internet, paquete, postgres, ceaza, puerto_app]
SIMBOLO = {"ok": "✓", "info": "·", "aviso": "⚠", "falla": "✗"}


def revisar() -> list[dict]:
    out = []
    for f in REVISIONES:
        try:
            out.append(f())
        except Exception as e:                               # noqa: BLE001 — una revisión rota no detiene las otras
            out.append(_r("aviso", f.__name__, f"no se pudo revisar: {type(e).__name__}: {e}"))
    return out


def imprimir(res: list[dict]) -> int:
    for r in res:
        print(f"      {SIMBOLO[r['estado']]} {r['que']}: {r['detalle']}", flush=True)
        if r["estado"] in ("falla", "aviso") and r.get("como"):
            print(f"        → {r['como']}", flush=True)
        if r["estado"] in ("falla", "aviso") and r.get("enlace"):
            print(f"        → Descarga / más información: {r['enlace']}", flush=True)
    fallas = [r for r in res if r["estado"] == "falla"]
    if fallas:
        print(f"\n      Falta {len(fallas)} requisito(s). Resuélvelo(s) con los enlaces de arriba y vuelve a ejecutar "
              f"{'Instalar ViQu-Huawei.cmd' if WINDOWS else './instalar_huawei.sh'}: lo que ya quedó hecho no se repite.", flush=True)
    return 1 if fallas else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, str(RAIZ))
    os.chdir(RAIZ)
    res = revisar()
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 1 if any(r["estado"] == "falla" for r in res) else 0
    return imprimir(res)


if __name__ == "__main__":
    sys.exit(main())
