"""Almacenamiento: UNA sola base de datos, PostgreSQL, en la central.

  * La central guarda todo en PostgreSQL: Bronze recibido de los gateways (`bronze_trama`), Silver (`silver_*`), Gold
    (`gold_*`), predicciones, métricas del modelo y el registro de alertas (`gold_alerta`). Esquema fijo en
    central/sql/; las tablas que produce la analítica las crea `escribir()` a partir del DataFrame.
  * El gateway de terreno NO usa base de datos (diagnóstico p. 8): guarda archivos Parquet (Bronze local, cuarentena) y
    su cola hacia la central. Para eso están `guardar_archivo()` y `leer_carpeta()`.

Conexión: config.DB_URL (EDGE_DB_URL o credenciales.json → postgres.url). Consultas con `?` como marcador.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import re
import threading
from pathlib import Path

import pandas as pd

import config as C

log = logging.getLogger("almacen")

try:
    import psycopg  # type: ignore
except ImportError:  # pragma: no cover
    psycopg = None

SQL = C.RAIZ / "central" / "sql"
MOTOR = "postgresql"
NULO = r"\N"            # marcador de nulo en la carga masiva (COPY … NULL '\N')


class SinBaseDeDatos(RuntimeError):
    pass


# =============================================================================== conexión
class _Postgres:
    """Conexión perezosa por hilo; si el servidor no responde, se reintenta cada 30 s."""

    def __init__(self):
        self.url = C.DB_URL
        self.local = threading.local()
        self.ok = None
        self.error = ""
        self.ult_intento = 0.0
        self.lock = threading.Lock()

    def disponible(self) -> bool:
        import time
        if psycopg is None:
            self.error = ("falta la librería psycopg en este Python: abre la app con «Abrir app.exe», que la instala "
                          "(o pip install -r requirements.txt)")
            return False
        if not self.url:
            self.error = ("falta la conexión: copia credenciales.ejemplo.json a credenciales.json y completa "
                          "postgres.url (docs/CREDENCIALES.md)")
            return False
        if self.ok:
            return True
        with self.lock:
            if self.ok is False and time.time() - self.ult_intento < 30:
                return False
            self.ult_intento = time.time()
            try:
                with psycopg.connect(self.url, connect_timeout=3) as c:
                    c.execute("SELECT 1")
                self.ok, self.error = True, ""
            except Exception as e:
                self.ok, self.error = False, str(e).strip().splitlines()[0][:200]
                log.warning("PostgreSQL no disponible: %s", self.error)
        return bool(self.ok)

    def conexion(self):
        if not self.disponible():
            raise SinBaseDeDatos(f"PostgreSQL no disponible: {self.error}")
        c = getattr(self.local, "c", None)
        if c is None or c.closed:
            c = psycopg.connect(self.url, connect_timeout=3, autocommit=True)
            self.local.c = c
        return c

    def fallo(self, e: Exception):
        if psycopg and isinstance(e, psycopg.OperationalError):
            self.ok, self.error = False, str(e).strip().splitlines()[0][:200]
            c = getattr(self.local, "c", None)
            if c is not None:
                try:
                    c.close()
                except Exception:
                    pass
            self.local.c = None


PG = _Postgres()


def disponible() -> bool:
    return PG.disponible()


def motor() -> str:
    return MOTOR if PG.disponible() else "sin base de datos"


def estado_motor() -> dict:
    return {"motor": motor(), "url": re.sub(r"//([^:@/]+):[^@]+@", r"//\1:***@", PG.url) if PG.url else "",
            "error": PG.error, "driver": getattr(psycopg, "__version__", None)}


def migrar() -> list[str]:
    """Aplica central/sql/*.sql en orden y los registra en migracion. Los de PostGIS son opcionales."""
    c = PG.conexion()
    c.execute("CREATE TABLE IF NOT EXISTS migracion (archivo text PRIMARY KEY, aplicado timestamptz DEFAULT now())")
    hechos = {r[0] for r in c.execute("SELECT archivo FROM migracion").fetchall()}
    aplicados = []
    for p in sorted(SQL.glob("*.sql")):
        if p.name in hechos:
            continue
        try:
            with c.transaction():
                c.execute(p.read_text(encoding="utf-8"))
                c.execute("INSERT INTO migracion (archivo) VALUES (%s)", (p.name,))
            aplicados.append(p.name)
        except Exception as e:
            if "postgis" in p.name:
                log.info("PostGIS (opcional) no instalado (%s): el mapa usa lat/lon sin índice espacial", str(e).splitlines()[0])
                continue
            raise
    return aplicados


def _sql(sql: str, params) -> tuple[str, tuple | None]:
    if not params:
        return sql, None
    return sql.replace("%", "%%").replace("?", "%s"), tuple(params)


def ejecutar(sql: str, params: tuple | list = ()) -> None:
    c = PG.conexion()
    try:
        c.execute(*_sql(sql, params))
    except Exception as e:
        PG.fallo(e)
        raise


def filas(sql: str, params: tuple | list = ()) -> list[dict]:
    c = PG.conexion()
    try:
        cur = c.execute(*_sql(sql, params))
        cols = [d.name for d in cur.description] if cur.description else []
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    except Exception as e:
        PG.fallo(e)
        raise


def consultar(sql: str, params: tuple | list = ()) -> pd.DataFrame:
    """Resultado de una consulta como DataFrame; las columnas timestamptz quedan como fechas UTC de pandas."""
    c = PG.conexion()
    try:
        cur = c.execute(*_sql(sql, params))
        cols = [d.name for d in cur.description]
        df = pd.DataFrame(cur.fetchall(), columns=cols)
    except Exception as e:
        PG.fallo(e)
        raise
    for col in df.columns:
        muestra = df[col].dropna()
        if len(muestra) and hasattr(muestra.iloc[0], "tzinfo") and hasattr(muestra.iloc[0], "isoformat"):
            df[col] = pd.to_datetime(df[col], utc=True)
        elif len(muestra) and type(muestra.iloc[0]).__name__ == "Decimal":
            df[col] = pd.to_numeric(df[col])
    return df


def tablas() -> list[str]:
    if not PG.disponible():
        return []
    return [r["t"] for r in filas("SELECT table_name AS t FROM information_schema.tables WHERE table_schema = 'public'")]


# =============================================================================== escritura
def _tipo(s: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if pd.api.types.is_integer_dtype(s):
        return "bigint"
    if pd.api.types.is_float_dtype(s):
        return "double precision"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "timestamptz"
    m = s.dropna()
    if len(m) and isinstance(m.iloc[0], (dict, list)):
        return "jsonb"
    if len(m) and isinstance(m.iloc[0], bool):
        return "boolean"
    return "text"


def _id(nombre: str) -> str:
    return '"' + nombre.replace('"', '""') + '"'


def escribir(tabla: str, df: pd.DataFrame, modo: str = "replace", borrar_desde: tuple[str, object] | None = None) -> None:
    """Guarda un DataFrame en una tabla (replace: la vuelve a crear; append: agrega). Carga masiva con COPY.
    borrar_desde=(columna, instante): con modo append, antes borra las filas con columna ≥ instante (en la misma
    transacción). Así el modo en vivo reemplaza solo el tramo recalculado."""
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", tabla):
        raise ValueError(f"nombre de tabla no válido: {tabla}")
    df = df.copy()
    if modo == "append":            # agregar a una tabla existente: los enteros de la tabla siguen siendo enteros
        enteros = {r["column_name"] for r in filas(
            "SELECT column_name FROM information_schema.columns WHERE table_name = ? AND data_type IN "
            "('bigint', 'integer', 'smallint')", [tabla])}
        for col in enteros & set(df.columns):
            df[col] = pd.to_numeric(df[col], errors="coerce").round().astype("Int64")
    tipos = {c: _tipo(df[c]) for c in df.columns}
    for c, t in tipos.items():
        if t == "jsonb":
            df[c] = df[c].map(lambda v: None if v is None else json.dumps(v, ensure_ascii=False, default=float))
        elif t == "timestamptz":
            s = df[c]
            df[c] = (s.dt.tz_convert("UTC") if s.dt.tz is not None else s.dt.tz_localize("UTC")).map(
                lambda v: None if pd.isna(v) else v.isoformat())
    c = PG.conexion()
    cols = ", ".join(f"{_id(k)} {v}" for k, v in tipos.items())
    buf = io.StringIO()
    # nulos con un marcador explícito (\N): un texto vacío sigue siendo texto vacío y no se confunde con NULL
    df.to_csv(buf, index=False, header=False, quoting=csv.QUOTE_NONNUMERIC, na_rep=NULO)
    buf.seek(0)
    try:
        with c.transaction():
            if modo == "replace":
                c.execute(f"DROP TABLE IF EXISTS {tabla}")
            c.execute(f"CREATE TABLE IF NOT EXISTS {tabla} ({cols})")
            if modo == "append" and borrar_desde is not None:
                c.execute(f"DELETE FROM {tabla} WHERE {_id(borrar_desde[0])} >= %s", (borrar_desde[1],))
            if len(df):
                lista = ", ".join(_id(k) for k in df.columns)
                with c.cursor().copy(f"COPY {tabla} ({lista}) FROM STDIN WITH (FORMAT csv, NULL '{NULO}', "
                                     f"FORCE_NULL ({lista}))") as cp:
                    while bloque := buf.read(1 << 20):
                        cp.write(bloque)
    except Exception as e:
        PG.fallo(e)
        raise


def copiar(tabla: str, columnas: list[str], datos: list[tuple], conflicto: str | None = None) -> int:
    """Carga masiva a una tabla con clave: COPY a una temporal y luego INSERT … ON CONFLICT (sin duplicar al reintentar).
    conflicto: None = DO NOTHING ante cualquier clave repetida; "UPDATE:clave|col_a,col_b" = actualizar."""
    if not datos:
        return 0
    c = PG.conexion()
    tmp = "_carga_" + re.sub(r"\W", "_", tabla)
    cols = ", ".join(columnas)
    try:
        with c.transaction():
            c.execute(f"CREATE TEMP TABLE IF NOT EXISTS {tmp} (LIKE {tabla} INCLUDING DEFAULTS) ON COMMIT DELETE ROWS")
            with c.cursor().copy(f"COPY {tmp} ({cols}) FROM STDIN") as cp:
                for fila in datos:
                    cp.write_row(fila)
            accion = "DO NOTHING"
            if conflicto and conflicto.startswith("UPDATE:"):
                clave, act = conflicto[7:].split("|")
                accion = f"({clave}) DO UPDATE SET " + ", ".join(f"{x} = EXCLUDED.{x}" for x in act.split(","))
            cur = c.execute(f"INSERT INTO {tabla} ({cols}) SELECT {cols} FROM {tmp} ON CONFLICT {accion}")
            return cur.rowcount
    except Exception as e:
        PG.fallo(e)
        raise


def upsert(tabla: str, filas_: list[dict], clave: list[str]) -> int:
    """Inserta o actualiza filas (dict) usando la clave primaria `clave`."""
    if not filas_:
        return 0
    columnas = list(filas_[0].keys())
    act = [x for x in columnas if x not in clave]
    return copiar(tabla, columnas, [tuple(f.get(k) for k in columnas) for f in filas_],
                  conflicto=f"UPDATE:{', '.join(clave)}|{','.join(act)}" if act else None)


# =============================================================================== lectura segura (API)
SOLO_LECTURA = re.compile(r"^\s*(with|select|table|values|explain)\b", re.I)
PROHIBIDO = re.compile(r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|call|do|vacuum|set\s+role)\b", re.I)


def consulta_lectura(sql: str, limite: int = 500) -> dict:
    """Consulta de solo lectura: transacción READ ONLY, 3 s como máximo y a lo más `limite` filas."""
    sql = sql.strip().rstrip(";")
    if ";" in sql or not SOLO_LECTURA.match(sql) or PROHIBIDO.search(sql):
        raise ValueError("solo se permiten consultas de lectura (SELECT/WITH), una a la vez")
    c = PG.conexion()
    try:
        with c.transaction():
            c.execute("SET TRANSACTION READ ONLY")
            c.execute("SET LOCAL statement_timeout = 3000")
            cur = c.execute(f"SELECT * FROM ({sql}) AS q LIMIT {int(limite) + 1}")
            cols = [d.name for d in cur.description]
            datos = cur.fetchall()
    except Exception as e:
        PG.fallo(e)
        raise
    return {"columnas": cols, "filas": [[_json(v) for v in r] for r in datos[:limite]], "truncado": len(datos) > limite}


def _json(v):
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if isinstance(v, (bytes, memoryview)):
        return bytes(v).hex()
    if isinstance(v, (int, float, str, bool)) or v is None:
        return v
    return json.loads(json.dumps(v, default=str))


# =============================================================================== archivos del gateway
def guardar_archivo(df: pd.DataFrame, carpeta: Path, nombre: str) -> Path:
    """Parquet (zstd): Bronze local y cuarentena del gateway, que no tiene base de datos."""
    carpeta.mkdir(parents=True, exist_ok=True)
    p = carpeta / f"{nombre}.parquet"
    df.to_parquet(p, index=False, compression="zstd")
    return p


def leer_carpeta(carpeta: Path) -> pd.DataFrame:
    partes = sorted(Path(carpeta).rglob("*.parquet"))
    if not partes:
        return pd.DataFrame()
    return pd.concat([pd.read_parquet(p) for p in partes], ignore_index=True)
