"""Instala la app en este equipo: credenciales, PostgreSQL, usuario y bases, datos y modelo ya entrenado.

Lo llaman los instaladores de la raíz («Instalar.cmd» en Windows, «instalar.sh» en Linux) después de preparar Python y las librerías y de la revisión previa (lanzador/verificar.py). Se puede repetir sin riesgo: lo que ya está
hecho se deja como está. Qué instala y qué crea, en INSTALACION.md.

  python -m lanzador.instalar                 # consola: si hace falta, pregunta la clave de un PostgreSQL ya instalado
  python -m lanzador.instalar --sin-preguntas # no pregunta nada (falla con instrucciones si necesita una clave)

Pasos:
  1. Credenciales: crea credenciales.json con claves al azar (usuario «vigia» de la app y, si se instala PostgreSQL
     aquí, el superusuario «postgres»). Si el archivo ya existe, solo completa lo que falte.
  2. PostgreSQL 17: si no está, lo instala con winget en modo desatendido (Windows pide permiso de administrador una
     vez). Si ya estaba, lo usa (pide la clave del superusuario solo si hace falta crear el usuario o las bases).
  3. Usuario y bases: crea el usuario «vigia_huawei» y las bases viqu_huawei (operación) y viqu_huawei_prueba
     (pruebas). Nombres propios: no toca el usuario «vigia» ni las bases de ViQu si están en el mismo equipo.
  4. Datos y modelo: carga en viqu la historia ya procesada (paquete/base) y copia el modelo YA ENTRENADO
     (paquete/modelos) a datos/modelos. No se entrena nada: el modelo se vuelve a entrenar solo si se agrega
     información histórica nueva (central/modelo.py → estado_modelo; python -m central.pipeline historia).
  5. Esquema: aplica las migraciones nuevas de central/sql y carga los equipos.
"""
from __future__ import annotations

import argparse
import getpass
import glob
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import string
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

RAIZ = Path(__file__).resolve().parents[1]
CRED = RAIZ / "credenciales.json"
PLANTILLA = RAIZ / "credenciales.ejemplo.json"
PAQUETE = RAIZ / "paquete"
SERVICIO = "postgresql-17"
WINGET_ID = "PostgreSQL.PostgreSQL.17"
PASOS = 5


def paso(n: int, texto: str):
    print(f"\n[{n}/{PASOS}] {texto}", flush=True)


def ok(texto: str):
    print(f"      ✓ {texto}", flush=True)


def aviso(texto: str):
    print(f"      · {texto}", flush=True)


# Rama ViQu-Huawei: instalador y lanzador propios en la raíz («Instalar ViQu-Huawei.cmd», «Abrir ViQu-Huawei.exe»)
INSTALADOR = "«Instalar ViQu-Huawei.cmd»" if os.name == "nt" else "./instalar_huawei.sh"
ABRIR = "doble clic en «Abrir ViQu-Huawei.exe»" if os.name == "nt" else "./abrir_huawei.sh"
ACTUALIZAR = (r".venv\Scripts\python -m central.pipeline historia" if os.name == "nt"
              else ".venv/bin/python -m central.pipeline historia")


def _so(texto: str) -> str:
    """Los mensajes nombran el instalador de Windows; en Linux, el de Linux."""
    return texto.replace("«Instalar.cmd»", INSTALADOR).replace("doble clic en «Abrir ViQu.exe»", ABRIR)


def falla(texto: str, *como: str):
    print(f"      ✗ {_so(texto)}", flush=True)
    for c in como:
        print(f"        → {_so(c)}", flush=True)


class Fallo(RuntimeError):
    pass


def clave_azar(n: int = 24) -> str:
    """Solo letras y números: así la clave no se rompe en una URL ni en la línea de comandos del instalador."""
    abc = string.ascii_letters + string.digits
    return "".join(secrets.choice(abc) for _ in range(n))


# ----------------------------------------------------------------------------------------------- 1. credenciales
def leer_cred() -> dict:
    try:
        return json.loads(CRED.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def guardar_cred(c: dict) -> None:
    CRED.write_text(json.dumps(c, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _con_clave(url: str, clave: str) -> str:
    u = urlsplit(url)
    return f"{u.scheme}://{u.username}:{quote(clave, safe='')}@{u.hostname}:{u.port or 5432}{u.path}"


def credenciales() -> dict:
    """Crea o completa credenciales.json. Devuelve la sección postgres."""
    nuevo = not CRED.exists()
    c = leer_cred() if not nuevo else json.loads(PLANTILLA.read_text(encoding="utf-8"))
    if nuevo:
        c["_ayuda"] = ("Creado por «Instalar.cmd» (lanzador/instalar.py). NO se sube a git. "
                       "Qué es cada clave: INSTALACION.md y docs/CREDENCIALES.md")
    pg = c.setdefault("postgres", {})
    cambios = []
    url = pg.get("url") or "postgresql://vigia_huawei:CLAVE@127.0.0.1:5432/viqu_huawei"   # aparte de ViQu
    u = urlsplit(url)
    prueba = pg.get("url_prueba") or f"{u.scheme}://{u.netloc}{u.path}_prueba"
    if urlsplit(prueba).path == u.path:
        raise Fallo("postgres.url_prueba apunta a la misma base que postgres.url: las pruebas borrarían los datos.",
                    "Corrige credenciales.json (la de prueba suele terminar en _prueba).")
    if u.password in (None, "", "CLAVE"):
        clave = clave_azar()
        pg["url"] = _con_clave(url, clave)
        pg["url_prueba"] = _con_clave(prueba, clave)
        cambios.append(f"clave al azar del usuario «{u.username}» (postgres.url y postgres.url_prueba)")
    elif not pg.get("url_prueba"):
        pg["url_prueba"] = prueba
        cambios.append("postgres.url_prueba")
    pg.setdefault("superusuario", "postgres")
    pg.setdefault("superusuario_clave", "")
    pg.setdefault("servicio", SERVICIO)
    guardar_cred(c)
    ok(("credenciales.json creado: " if nuevo else "credenciales.json completado: ") + ", ".join(cambios)
       if cambios else "credenciales.json ya estaba completo")
    return pg


# ----------------------------------------------------------------------------------------------- 2. PostgreSQL
WINDOWS = os.name == "nt"


def _sc(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["sc", *args], capture_output=True, text=True, errors="replace")


def _sudo(*args: str, entrada: str | None = None, capturar: bool = False) -> subprocess.CompletedProcess:
    """Comando como administrador en Linux (sudo pide la clave del usuario en la terminal; como root no hace falta)."""
    pre = [] if os.geteuid() == 0 else ["sudo"]
    return subprocess.run([*pre, *args], input=entrada, text=True, capture_output=capturar)


def _como_postgres(*args: str, entrada: str | None = None, capturar: bool = True) -> subprocess.CompletedProcess:
    """Comando como el usuario de sistema «postgres» (Linux): sudo -u postgres, o runuser si ya se es root."""
    pre = ["runuser", "-u", "postgres", "--"] if os.geteuid() == 0 else ["sudo", "-u", "postgres"]
    return subprocess.run([*pre, *args], input=entrada, text=True, capture_output=capturar)


def buscar_servicio(preferido: str) -> str | None:
    """Nombre del servicio de PostgreSQL: en Windows el de credenciales.json o cualquiera «postgresql*»; en Linux
    «postgresql» si está instalado (paquete del sistema)."""
    if not WINDOWS:
        return "postgresql" if (shutil.which("psql") or shutil.which("pg_ctlcluster")
                                or glob.glob("/usr/lib/postgresql/*/bin/postgres")
                                or glob.glob("/usr/bin/postgres*")) else None
    if "RUNNING" in _sc("query", preferido).stdout or "STOPPED" in _sc("query", preferido).stdout:
        return preferido
    nombres = re.findall(r"SERVICE_NAME:\s*(postgresql\S*)", _sc("query", "state=", "all").stdout, re.I)
    nombres.sort(key=lambda n: ("17" not in n, n))
    return nombres[0] if nombres else None


def puerto_abierto(host: str, puerto: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex((host, puerto)) == 0


def bin_postgres(servicio: str | None = None) -> Path | None:
    """Carpeta bin de PostgreSQL (pg_dump; lo usa lanzador/empaquetar.py): la del servicio, la estándar o el PATH."""
    if servicio and WINDOWS:
        m = re.search(r'BINARY_PATH_NAME\s*:\s*"?([^"]+?pg_ctl\.exe)', _sc("qc", servicio).stdout, re.I)
        if m and Path(m.group(1)).parent.joinpath("pg_dump.exe").exists():
            return Path(m.group(1)).parent
    patron = r"C:\Program Files\PostgreSQL\*\bin" if WINDOWS else "/usr/lib/postgresql/*/bin"
    for d in sorted(glob.glob(patron), key=lambda p: int(re.sub(r"\D", "", p) or 0), reverse=True):
        if Path(d, "pg_dump.exe" if WINDOWS else "pg_dump").exists():
            return Path(d)
    w = shutil.which("pg_dump")
    return Path(w).parent if w else None


def _instalar_postgres_windows(pg: dict) -> None:
    if not pg.get("superusuario_clave"):
        pg["superusuario_clave"] = clave_azar()
        c = leer_cred()
        c["postgres"] = pg
        guardar_cred(c)                                   # se guarda ANTES de instalar: así nunca se pierde
        ok("clave al azar del superusuario «postgres» guardada en credenciales.json")
    if not shutil.which("winget"):
        raise Fallo("No está winget para instalar PostgreSQL.",
                    "Descárgalo de https://www.postgresql.org/download/windows/ (versión 17), usa como clave del "
                    f"superusuario la de credenciales.json → postgres.superusuario_clave y como nombre de servicio "
                    f"«{SERVICIO}»; luego vuelve a ejecutar «Instalar.cmd».")
    print("      Instalando PostgreSQL 17 con winget (unos minutos; Windows pedirá permiso de administrador)…",
          flush=True)
    opciones = (f"--mode unattended --unattendedmodeui minimal --superpassword {pg['superusuario_clave']} "
                f"--servicename {SERVICIO} --serverport 5432 --disable-components stackbuilder")
    r = subprocess.run(["winget", "install", "-e", "--id", WINGET_ID, "--accept-source-agreements",
                        "--accept-package-agreements", "--override", opciones])
    servicio = None
    for _ in range(60):
        servicio = buscar_servicio(SERVICIO)
        if servicio and puerto_abierto("127.0.0.1", 5432):
            break
        time.sleep(2)
    if not servicio:
        raise Fallo(f"winget terminó (código {r.returncode}) pero no aparece el servicio de PostgreSQL.",
                    "Revisa el mensaje de arriba; si cancelaste el permiso de administrador, vuelve a ejecutar "
                    "«Instalar.cmd».")
    pg["servicio"] = servicio
    ok(f"PostgreSQL 17 instalado (servicio «{servicio}», puerto 5432, inicio automático)")


# Linux: el PostgreSQL de la distribución (cualquier versión ≥ 13 sirve: el paquete es SQL y no depende de pg_restore)
GESTORES = {
    "apt-get": [["apt-get", "update"], ["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", "postgresql"]],
    "dnf": [["dnf", "install", "-y", "postgresql-server", "postgresql"]],
    "zypper": [["zypper", "--non-interactive", "install", "postgresql-server", "postgresql"]],
    "pacman": [["pacman", "-S", "--noconfirm", "--needed", "postgresql"]],
}


def _datos_vacios_linux() -> str | None:
    """Carpeta de datos de PostgreSQL sin inicializar (Fedora, openSUSE y Arch no la crean al instalar)."""
    for d in ("/var/lib/pgsql/data", "/var/lib/postgres/data"):
        if _sudo("test", "-d", d, capturar=True).returncode == 0 and \
                _sudo("test", "-f", f"{d}/PG_VERSION", capturar=True).returncode != 0:
            return d
        if _sudo("test", "-d", str(Path(d).parent), capturar=True).returncode == 0 and \
                _sudo("test", "-e", d, capturar=True).returncode != 0:
            return d
    return None


def _inicializar_linux() -> None:
    d = _datos_vacios_linux()
    if not d:
        return
    if shutil.which("postgresql-setup"):                  # Fedora / RHEL
        _sudo("postgresql-setup", "--initdb")
    else:                                                 # Arch, openSUSE
        initdb = shutil.which("initdb") or next(iter(glob.glob("/usr/lib/postgresql*/bin/initdb")), "initdb")
        _sudo("install", "-d", "-o", "postgres", "-g", "postgres", "-m", "700", d)
        _como_postgres(initdb, "-D", d, "--encoding=UTF8", "--locale=C.UTF-8", capturar=False)
    ok(f"carpeta de datos de PostgreSQL inicializada ({d})")


def _hay_systemd() -> bool:
    return Path("/run/systemd/system").exists()


def iniciar_servicio_linux() -> None:
    if puerto_abierto("127.0.0.1", 5432):
        return
    _inicializar_linux()
    if _hay_systemd():
        _sudo("systemctl", "enable", "--now", "postgresql", capturar=True)
    else:                                                 # WSL o contenedores sin systemd
        if shutil.which("pg_ctlcluster"):
            _sudo("service", "postgresql", "start", capturar=True)
        else:
            datos = next((d for d in ("/var/lib/pgsql/data", "/var/lib/postgres/data")
                          if _sudo("test", "-f", f"{d}/PG_VERSION", capturar=True).returncode == 0), None)
            pg_ctl = shutil.which("pg_ctl") or "pg_ctl"
            if datos:
                _como_postgres(pg_ctl, "-D", datos, "-l", f"{datos}/arranque.log", "-w", "start")
    for _ in range(30):
        if puerto_abierto("127.0.0.1", 5432):
            return
        time.sleep(1)
    raise Fallo("PostgreSQL está instalado pero no responde en 127.0.0.1:5432.",
                "Inícialo: sudo systemctl start postgresql (o sudo service postgresql start) y vuelve a ejecutar "
                "./instalar_huawei.sh.")


def _instalar_postgres_linux() -> None:
    gestor = next((g for g in GESTORES if shutil.which(g)), None)
    if not gestor:
        raise Fallo("No se reconoció el gestor de paquetes (apt, dnf, zypper o pacman).",
                    "Instala PostgreSQL (13 o superior) con el de tu distribución y vuelve a ejecutar ./instalar_huawei.sh.")
    print(f"      Instalando PostgreSQL con {gestor} (pide la clave de administrador con sudo)…", flush=True)
    for cmd in GESTORES[gestor]:
        if _sudo(*cmd).returncode != 0:
            raise Fallo(f"Falló: sudo {' '.join(cmd)}", "Revisa el mensaje de arriba y vuelve a ejecutar ./instalar_huawei.sh.")
    ok(f"PostgreSQL instalado con {gestor}")


def postgres(pg: dict) -> None:
    app = urlsplit(pg["url"])
    host, puerto = app.hostname or "127.0.0.1", app.port or 5432
    if WINDOWS:
        servicio = buscar_servicio(pg.get("servicio") or SERVICIO)
        if servicio:
            pg["servicio"] = servicio
            iniciar_servicio(servicio)
            ok(f"PostgreSQL ya estaba instalado (servicio «{servicio}»)")
        elif puerto_abierto(host, puerto):
            ok(f"hay un PostgreSQL respondiendo en {host}:{puerto}: se usa ese")
        else:
            _instalar_postgres_windows(pg)
    else:
        if puerto_abierto(host, puerto):
            ok(f"PostgreSQL ya responde en {host}:{puerto}")
        else:
            if buscar_servicio("postgresql"):
                ok("PostgreSQL ya estaba instalado")
            else:
                _instalar_postgres_linux()
            iniciar_servicio_linux()
            ok(f"PostgreSQL responde en {host}:{puerto}")
        pg["servicio"] = "postgresql"
    c = leer_cred()
    c["postgres"] = pg
    guardar_cred(c)


def iniciar_servicio(servicio: str) -> None:
    if not WINDOWS:
        iniciar_servicio_linux()
        return
    if "RUNNING" in _sc("query", servicio).stdout:
        return
    print(f"      El servicio {servicio} está detenido: iniciándolo (puede pedir permiso de administrador)…", flush=True)
    r = _sc("start", servicio)
    if r.returncode == 5 or "5:" in r.stdout:
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Start-Process sc.exe -ArgumentList 'start {servicio}' -Verb RunAs -WindowStyle Hidden"],
                       capture_output=True)
    for _ in range(30):
        if "RUNNING" in _sc("query", servicio).stdout:
            return
        time.sleep(1)


# ----------------------------------------------------------------------------------------------- 3. usuario y bases
def _conectar(url: str | None = None, **kw):
    import psycopg
    return psycopg.connect(url, connect_timeout=5, autocommit=True, **kw) if url else \
        psycopg.connect(connect_timeout=5, autocommit=True, **kw)


def _app_conecta(url: str) -> bool:
    try:
        with _conectar(url):
            return True
    except Exception:                                          # noqa: BLE001
        return False


def _super(pg: dict, interactivo: bool):
    """Conexión como superusuario a la base «postgres». Pregunta la clave si no está o no sirve (solo en consola)."""
    app = urlsplit(pg["url"])
    datos = dict(host=app.hostname or "127.0.0.1", port=app.port or 5432, dbname="postgres",
                 user=pg.get("superusuario") or "postgres")
    clave, intentos = pg.get("superusuario_clave") or "", 0
    while True:
        if clave:
            try:
                cx = _conectar(password=clave, **datos)
                if clave != pg.get("superusuario_clave"):
                    pg["superusuario_clave"] = clave
                    c = leer_cred()
                    c["postgres"] = pg
                    guardar_cred(c)
                    ok("clave del superusuario guardada en credenciales.json")
                return cx
            except Exception as e:                             # noqa: BLE001
                error = str(e).strip().splitlines()[0]
                if not interactivo or intentos >= 3:
                    raise Fallo(f"No se pudo entrar como superusuario «{datos['user']}»: {error}",
                                "Pon la clave del superusuario de PostgreSQL (la que se eligió al instalarlo) en "
                                "credenciales.json → postgres.superusuario_clave y vuelve a ejecutar "
                                "«Instalar.cmd».")
                print(f"      Esa clave no sirvió ({error}).", flush=True)
        elif not interactivo:
            raise Fallo("Falta la clave del superusuario de PostgreSQL para crear el usuario y las bases.",
                        "Ponla en credenciales.json → postgres.superusuario_clave y vuelve a ejecutar "
                        "«Instalar.cmd».")
        intentos += 1
        print("      PostgreSQL ya estaba instalado en este equipo. Para crear el usuario y las bases de la app hace "
              "falta, una sola vez,", flush=True)
        clave = getpass.getpass(f"      la clave del superusuario «{datos['user']}» (no se muestra al escribir): ")


def _psql_como_postgres(sentencias: list[str]) -> None:
    """Linux: ejecuta SQL como el usuario de sistema «postgres» (autenticación peer, sin clave)."""
    psql = shutil.which("psql") or next(iter(sorted(glob.glob("/usr/lib/postgresql/*/bin/psql"))), "psql")
    sql = "\n".join(sentencias) + "\n"
    args = [psql, "-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", "postgres"]
    r = _como_postgres(*args, entrada=sql)
    if r.returncode != 0:
        raise Fallo("No se pudo ejecutar SQL como el usuario «postgres»: " + (r.stderr or r.stdout).strip()[:300])


def _psql_valor(consulta: str) -> str:
    psql = shutil.which("psql") or next(iter(sorted(glob.glob("/usr/lib/postgresql/*/bin/psql"))), "psql")
    args = [psql, "-X", "-At", "-d", "postgres", "-c", consulta]
    r = _como_postgres(*args)
    return (r.stdout or "").strip()


def _hba_con_clave_linux() -> None:
    """Fedora/RHEL/openSUSE traen «ident» para las conexiones TCP locales: la app entra con usuario y clave, así que se
    cambia a scram-sha-256 (solo las líneas «host»)."""
    hba = _psql_valor("SHOW hba_file")
    if not hba:
        return
    r = _sudo("cat", hba, capturar=True)
    nuevo, cambio = [], False
    for linea in r.stdout.splitlines():
        partes = linea.split()
        if partes and partes[0] in ("host", "hostssl") and partes[-1] in ("ident", "peer", "trust"):
            linea = linea[: linea.rstrip().rfind(partes[-1])] + "scram-sha-256"
            cambio = True
        nuevo.append(linea)
    if cambio:
        _sudo("cp", hba, hba + ".antes_alerta", capturar=True)
        _sudo("tee", hba, entrada="\n".join(nuevo) + "\n", capturar=True)
        _psql_como_postgres(["SELECT pg_reload_conf();"])
        ok(f"conexiones locales con usuario y clave (scram-sha-256) en {hba}; copia en {hba}.antes_alerta")


def usuario_y_bases(pg: dict, interactivo: bool) -> None:
    app = urlsplit(pg["url"])
    bases = [urlsplit(u).path.lstrip("/") for u in (pg["url"], pg.get("url_prueba")) if u]
    if all(_app_conecta(u) for u in (pg["url"], pg.get("url_prueba")) if u):
        ok(f"el usuario «{app.username}» entra a {', '.join(bases)}")
        return
    usuario, clave = app.username, app.password
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", usuario) or not re.fullmatch(r"[A-Za-z0-9]+", clave or ""):
        raise Fallo("El usuario de postgres.url debe ser letras, números o _, y su clave solo letras y números.")
    if not WINDOWS and not _clave_super_sirve(pg):
        # Linux: como el usuario de sistema «postgres» (sudo), sin pedir ni guardar la clave del superusuario
        existe = _psql_valor(f"SELECT 1 FROM pg_roles WHERE rolname = '{usuario}'") == "1"
        sql = [f"{'ALTER' if existe else 'CREATE'} ROLE \"{usuario}\" LOGIN PASSWORD '{clave}';"]
        ok(f"usuario «{usuario}» " + ("con la clave de credenciales.json" if existe else "creado (sin permisos de superusuario)"))
        for b in bases:
            if _psql_valor(f"SELECT 1 FROM pg_database WHERE datname = '{b}'") != "1":
                sql.append(f"CREATE DATABASE \"{b}\" OWNER \"{usuario}\" ENCODING 'UTF8' TEMPLATE template0;")
                ok(f"base «{b}» creada")
            else:
                aviso(f"la base «{b}» ya existía")
        _psql_como_postgres(sql)
        _hba_con_clave_linux()
        return
    from psycopg import sql
    with _super(pg, interactivo) as cx:
        lit = sql.Literal(clave)
        if cx.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [usuario]).fetchone():
            cx.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(usuario), lit))
            ok(f"usuario «{usuario}»: clave igualada a la de credenciales.json")
        else:
            cx.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(usuario), lit))
            ok(f"usuario «{usuario}» creado (sin permisos de superusuario)")
        for b in bases:
            if not cx.execute("SELECT 1 FROM pg_database WHERE datname = %s", [b]).fetchone():
                cx.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(
                    sql.Identifier(b), sql.Identifier(usuario)))
                ok(f"base «{b}» creada")
            else:
                aviso(f"la base «{b}» ya existía")


def _clave_super_sirve(pg: dict) -> bool:
    if not pg.get("superusuario_clave"):
        return False
    app = urlsplit(pg["url"])
    try:
        with _conectar(host=app.hostname or "127.0.0.1", port=app.port or 5432, dbname="postgres",
                       user=pg.get("superusuario") or "postgres", password=pg["superusuario_clave"]):
            return True
    except Exception:                                          # noqa: BLE001
        return False


# ----------------------------------------------------------------------------------------------- 4. datos y modelo
def manifiesto() -> dict:
    try:
        return json.loads((PAQUETE / "manifiesto.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _base_tiene_datos(url: str) -> tuple[bool, bool]:
    """(tiene la historia procesada, tiene algo en el esquema historico)."""
    with _conectar(url) as cx:
        gold = cx.execute("SELECT to_regclass('public.gold_serie_5min') IS NOT NULL").fetchone()[0]
        hist = cx.execute("SELECT to_regclass('historico.lluvia_horaria') IS NOT NULL").fetchone()[0]
        n_hist = cx.execute("SELECT COUNT(*) FROM historico.lluvia_horaria").fetchone()[0] if hist else 0
        n_gold = cx.execute("SELECT COUNT(*) FROM gold_serie_5min").fetchone()[0] if gold else 0
    return n_gold > 0, n_hist > 0


def restaurar_sql(url: str, lineas) -> dict:
    """Carga un volcado SQL «plano» de pg_dump (sentencias + bloques COPY) con psycopg, en UNA transacción. No usa
    pg_restore ni psql: funciona igual en Windows y Linux y con cualquier versión del servidor ≥ 13. Se omiten las
    metaórdenes de psql (\\restrict) y los SET que un servidor más antiguo no conoce."""
    import psycopg
    n = {"sentencias": 0, "copias": 0, "filas": 0, "set_omitidos": 0}
    with psycopg.connect(url, connect_timeout=10) as cx:
        cx.execute("SET client_encoding = 'UTF8'")
        with cx.transaction():
            buf: list[str] = []
            it = iter(lineas)
            for linea in it:
                if not buf:
                    s = linea.strip()
                    if not s or s.startswith("--") or linea.startswith("\\"):
                        continue
                    if linea.startswith("COPY "):
                        with cx.cursor().copy(s.rstrip(";")) as cp:
                            lote: list[str] = []
                            tam = 0
                            for d in it:
                                if d.rstrip("\r\n") == "\\.":
                                    break
                                lote.append(d)
                                tam += len(d)
                                n["filas"] += 1
                                if tam > 1 << 20:
                                    cp.write("".join(lote))
                                    lote, tam = [], 0
                            if lote:
                                cp.write("".join(lote))
                        n["copias"] += 1
                        continue
                buf.append(linea)
                if linea.rstrip().endswith(";"):
                    sentencia = "".join(buf)
                    buf = []
                    if sentencia.lstrip().upper().startswith("SET "):
                        try:
                            with cx.transaction():
                                cx.execute(sentencia)
                        except psycopg.Error:
                            n["set_omitidos"] += 1          # parámetro de una versión más nueva (transaction_timeout)
                        continue
                    cx.execute(sentencia)
                    n["sentencias"] += 1
    return n


def cargar_base(pg: dict) -> bool:
    """Carga paquete/base en la base de operación si está vacía. Devuelve True si cargó."""
    import gzip
    m = manifiesto()
    if not m.get("base"):
        falla("No está el paquete de datos (paquete/manifiesto.json).",
              "Sin él la app abre vacía y habría que generar la historia y entrenar (python -m central.pipeline "
              "historia, ~25 min).")
        return False
    con_gold, con_hist = _base_tiene_datos(pg["url"])
    if con_gold:
        ok("la base ya tiene la historia procesada: no se toca")
        return False
    if con_hist:
        falla("La base no tiene la historia procesada pero sí datos históricos cargados a mano: no se sobrescriben.",
              "Para usar el paquete: borra la base viqu y vuelve a ejecutar el instalador; o genera la historia "
              "con python -m central.pipeline historia.")
        return False
    partes = [PAQUETE / "base" / p for p in m["base"]["partes"]]
    if faltan := [p.name for p in partes if not p.exists()]:
        raise Fallo(f"Faltan partes del paquete: {', '.join(faltan)}", "Vuelve a descargar el repositorio.")
    print(f"      Cargando la historia procesada ({m['base']['mb']:.0f} MB comprimidos, ~1 min)…", flush=True)
    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        sql_gz = Path(tmp) / "viqu.sql.gz"
        h = hashlib.sha256()
        with open(sql_gz, "wb") as f:
            for p in partes:
                b = p.read_bytes()
                h.update(b)
                f.write(b)
        if h.hexdigest() != m["base"]["sha256"]:
            raise Fallo("El paquete de datos está dañado (sha256 distinto).", "Vuelve a descargar el repositorio.")
        with _conectar(pg["url"]) as cx:                      # base recién creada: quita lo que hayan dejado migraciones
            cx.execute("DROP SCHEMA IF EXISTS historico CASCADE")
            for (t,) in cx.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall():
                cx.execute(f'DROP TABLE IF EXISTS public."{t}" CASCADE')
            for (v,) in cx.execute("SELECT viewname FROM pg_views WHERE schemaname = 'public'").fetchall():
                cx.execute(f'DROP VIEW IF EXISTS public."{v}" CASCADE')
        with gzip.open(sql_gz, "rt", encoding="utf-8", newline="") as f:
            try:
                n = restaurar_sql(pg["url"], f)
            except Exception as e:                             # noqa: BLE001
                raise Fallo("No se pudo cargar la historia: " + str(e).strip().splitlines()[0][:300])
    filas = f"{n['filas']:,}".replace(",", ".")
    ok(f"historia procesada cargada en {time.time() - t0:.0f} s ({n['copias']} tablas, {filas} filas; "
       f"paquete del {m.get('creado', '?')[:10]})")
    return True


def copiar_modelo_y_datos() -> None:
    """Modelo entrenado y archivos que la app lee de datos/. No pisa un modelo que ya esté (p. ej. reentrenado aquí)."""
    datos = RAIZ / "datos"
    modelos = datos / "modelos"
    if (modelos / "metricas.json").exists():
        ok("datos/modelos ya tiene un modelo: se conserva")
    elif (PAQUETE / "modelos" / "metricas.json").exists():
        modelos.mkdir(parents=True, exist_ok=True)
        for p in (PAQUETE / "modelos").iterdir():
            shutil.copy2(p, modelos / p.name)
        meta = json.loads((modelos / "metricas.json").read_text(encoding="utf-8"))
        ok(f"modelo ya entrenado copiado a datos/modelos ({len(meta.get('horizontes_min', []))} horizontes, "
           f"{meta.get('motor_ml', '?')}, entrenado {str(meta.get('entrenado', '?'))[:10]}): no se reentrena")
    else:
        falla("No está el modelo entrenado en paquete/modelos.")
    for p in (PAQUETE / "datos").rglob("*") if (PAQUETE / "datos").exists() else []:
        if p.is_file():
            destino = datos / p.relative_to(PAQUETE / "datos")
            if not destino.exists():
                destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, destino)


# ----------------------------------------------------------------------------------------------- principal
def esquema_y_modelo() -> None:
    os.environ.pop("EDGE_DB_URL", None)
    sys.path.insert(0, str(RAIZ))
    from central.carga import preparar_base
    from central.modelo import estado_modelo
    nuevas = preparar_base()
    ok("esquema al día" + (f" (migraciones nuevas: {', '.join(nuevas)})" if nuevas else ""))
    from herramientas import mover_historia
    m = mover_historia.mover()
    if m.get("movida"):
        ok(f"historia de entrenamiento movida a fechas antiguas ({m['ahora']}): las corridas en vivo usan fechas reales")
    e = estado_modelo()
    if e["al_dia"]:
        ok("el modelo está al día con la información histórica: no hace falta entrenar")
    elif e["entrenado"]:
        aviso("hay información histórica nueva desde el último entrenamiento: " + "; ".join(e["cambios"]))
        aviso(f"para reentrenar: {ACTUALIZAR} (~25 min)")
    else:
        falla("No hay modelo entrenado: " + "; ".join(e["cambios"]))


def instalar(interactivo: bool = True) -> int:
    os.chdir(RAIZ)
    print("═" * 78)
    print(" Instalación · ViQu-Huawei, Vigía de Quebrada (detalle en ViQu-Huawei/INSTALACION.md)")
    print("═" * 78)
    try:
        paso(1, "Credenciales (credenciales.json)")
        pg = credenciales()
        paso(2, "PostgreSQL 17" if WINDOWS else "PostgreSQL")
        postgres(pg)
        paso(3, "Usuario de la app y bases de datos")
        usuario_y_bases(pg, interactivo)
        paso(4, "Datos y modelo ya entrenado")
        cargar_base(pg)
        copiar_modelo_y_datos()
        paso(5, "Esquema de la base y estado del modelo")
        esquema_y_modelo()
    except Fallo as e:
        falla(*e.args)
        return 1
    print(f"\n  Listo. Para abrir la app: {ABRIR}.\n", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Instala la app en este equipo")
    ap.add_argument("--sin-preguntas", action="store_true")
    a = ap.parse_args()
    return instalar(interactivo=not a.sin_preguntas and sys.stdin.isatty())


if __name__ == "__main__":
    sys.exit(main())
