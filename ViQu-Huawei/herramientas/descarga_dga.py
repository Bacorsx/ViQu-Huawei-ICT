"""Carga caudal y altura de la DGA en el esquema `historico` (docs/DATOS_MODELO.md §2, fila 2) y lo analiza.

  python -m herramientas.descarga_dga archivo.xlsx [otro.csv …]   # carga uno o más archivos y corre el análisis
  python -m herramientas.descarga_dga carpeta/ --codigo 300040     # todo lo de una carpeta, si el archivo no dice la estación
  python -m herramientas.descarga_dga archivo.csv --validado       # datos ya validados por la DGA (por defecto: provisorios)

La DGA no tiene una API abierta: los datos se bajan a mano de BNA Consultas (snia.mop.gob.cl/BNAConsultas/reportes) o
llegan por Ley de Transparencia. Por eso el lector es tolerante con la forma del archivo:
  * Excel (.xlsx, necesita la librería openpyxl) o CSV (separado por coma o punto y coma);
  * busca la fila de títulos (la que tiene «fecha») debajo de un bloque de encabezado con los datos de la estación;
  * reconoce las columnas por su nombre: fecha, hora (opcional), caudal (m3/s), altura o nivel (en m o cm);
  * la estación sale del código BNA (p. ej. 04320001-1) o del código nacional que aparezca en el encabezado o en el
    nombre del archivo, o de --codigo.
Si un archivo no se reconoce, se informa qué columna faltó. Formato mínimo que siempre se acepta (CSV):
    fecha_hora,caudal_m3s,altura_cm
    2017-05-11 14:00,12.4,85
Cada archivo se guarda tal cual en datos/dga/ con su SHA-256 en historico.procedencia, y el dato queda marcado como
provisorio salvo --validado. Datos de la Dirección General de Aguas (MOP): citar la fuente.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import config as C

DIR = C.DATOS / "dga"
TZ = "America/Santiago"                       # la DGA publica en hora de Chile
RE_BNA = re.compile(r"\b(\d{8}-[\dkK])\b")
RE_NACIONAL = re.compile(r"\b(\d{6})\b")


class FormatoNoReconocido(ValueError):
    pass


def _tabla_cruda(ruta: Path) -> pd.DataFrame:
    """El archivo como tabla de texto sin títulos (cada celda, un texto)."""
    if ruta.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        try:
            return pd.read_excel(ruta, header=None, dtype=str)
        except ImportError as e:
            raise FormatoNoReconocido(f"para leer Excel falta la librería ({e}); guarda el archivo como CSV o instala "
                                      "openpyxl en .venv") from e
    texto = ruta.read_bytes().decode("utf-8-sig", errors="replace")
    sep = ";" if texto.count(";") > texto.count(",") else ","
    filas = [l.split(sep) for l in texto.splitlines()]
    ancho = max((len(f) for f in filas), default=0)
    return pd.DataFrame([f + [None] * (ancho - len(f)) for f in filas], dtype=object)


def _columna(titulos: list[str], *patrones: str) -> int | None:
    for p in patrones:
        for i, t in enumerate(titulos):
            if re.search(p, t):
                return i
    return None


def normalizar(cruda: pd.DataFrame, codigo: str | None = None, nombre_archivo: str = "") -> tuple[str | None, pd.DataFrame]:
    """(código de estación, DataFrame ts [UTC], caudal_m3s, altura_cm) desde la tabla cruda."""
    cruda = cruda.fillna("").astype(str)
    fila_tit = next((i for i in range(min(len(cruda), 60))
                     if any(re.search(r"\bfecha", c.strip().lower()) for c in cruda.iloc[i])), None)
    if fila_tit is None:
        raise FormatoNoReconocido("no hay una fila de títulos con «fecha»")
    titulos = [c.strip().lower() for c in cruda.iloc[fila_tit]]
    encabezado = " ".join(" ".join(cruda.iloc[i]) for i in range(fila_tit)) + " " + nombre_archivo
    if codigo is None:
        m = RE_BNA.search(encabezado) or RE_NACIONAL.search(encabezado)
        codigo = m.group(1) if m else None
    i_fecha = _columna(titulos, r"fecha.?hora", r"^fecha", r"fecha")
    i_hora = _columna(titulos, r"^hora")
    i_caudal = _columna(titulos, r"caudal", r"m3/s", r"m³/s")
    i_altura = _columna(titulos, r"altura", r"nivel")
    if i_caudal is None and i_altura is None:
        raise FormatoNoReconocido(f"no hay columna de caudal ni de altura (títulos: {titulos})")
    datos = cruda.iloc[fila_tit + 1:]
    texto_fecha = datos.iloc[:, i_fecha].str.strip()
    if i_hora is not None and i_hora != i_fecha:
        texto_fecha = texto_fecha + " " + datos.iloc[:, i_hora].str.strip()
    ts = pd.to_datetime(texto_fecha, dayfirst=True, errors="coerce", format="mixed")

    def num(i):
        if i is None:
            return pd.Series(float("nan"), index=datos.index)
        return pd.to_numeric(datos.iloc[:, i].str.strip().str.replace(",", ".", regex=False), errors="coerce")

    altura = num(i_altura)
    if i_altura is not None and not re.search(r"(^|[^a-z])cm\b", titulos[i_altura]):
        altura = altura * 100.0                                            # la DGA publica la altura en metros
    df = pd.DataFrame({"ts": ts, "caudal_m3s": num(i_caudal), "altura_cm": altura}).dropna(subset=["ts"])
    df = df[df[["caudal_m3s", "altura_cm"]].notna().any(axis=1)]
    if df.empty:
        raise FormatoNoReconocido("no quedó ninguna fila con fecha y dato")
    df["ts"] = df["ts"].dt.tz_localize(TZ, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")
    return codigo, df.dropna(subset=["ts"])


def horario(df: pd.DataFrame) -> pd.DataFrame:
    """Promedio y máximo por hora (los datos en línea vienen cada 15 min o cada hora)."""
    g = df.set_index("ts").sort_index()
    out = pd.DataFrame({"caudal_m3s": g["caudal_m3s"].resample("1h").mean(),
                        "caudal_max_m3s": g["caudal_m3s"].resample("1h").max(),
                        "altura_cm": g["altura_cm"].resample("1h").mean()})
    return out.dropna(how="all").reset_index()


def _codigo_nacional(codigo: str | None, est: pd.DataFrame) -> str | None:
    """Acepta código nacional (300040) o BNA (04320001-1) y devuelve el nacional de historico.estacion."""
    if codigo is None:
        return None
    if codigo in set(est["codigo"]):
        return codigo
    m = est[est["codigo_bna"].fillna("").str.upper() == codigo.upper()]
    return m["codigo"].iloc[0] if len(m) else codigo


def cargar(rutas: list[Path], codigo: str | None = None, validado: bool = False) -> list[dict]:
    from comun import almacen as A
    A.migrar()
    est = A.consultar("SELECT codigo, codigo_bna FROM historico.estacion WHERE fuente = 'dga'")
    DIR.mkdir(parents=True, exist_ok=True)
    salida = []
    for ruta in rutas:
        try:
            cod, df = normalizar(_tabla_cruda(ruta), codigo, ruta.name)
        except FormatoNoReconocido as e:
            salida.append({"archivo": ruta.name, "error": str(e)})
            continue
        cod = _codigo_nacional(cod, est)
        if not cod:
            salida.append({"archivo": ruta.name, "error": "no se encontró el código de la estación: usa --codigo"})
            continue
        sha = hashlib.sha256(ruta.read_bytes()).hexdigest()
        copia = DIR / f"{sha[:16]}{ruta.suffix.lower()}"
        if not copia.exists():
            shutil.copyfile(ruta, copia)                                   # el archivo original, tal cual
        A.copiar("historico.procedencia", ["sha256", "fuente", "origen", "licencia", "descargado"],
                 [(sha, "dga", f"{ruta.name} → datos/dga/{copia.name}", "DGA (MOP): citar la fuente",
                   datetime.now(timezone.utc))])
        if cod not in set(est["codigo"]):
            A.copiar("historico.estacion", ["fuente", "codigo", "nombre", "institucion", "variables"],
                     [("dga", cod, f"Estación DGA {cod}", "DGA", "caudal")])
        h = horario(df)
        n = A.copiar("historico.caudal_horario",
                     ["fuente", "codigo", "ts", "caudal_m3s", "caudal_max_m3s", "altura_cm", "provisorio", "sha256"],
                     [("dga", cod, r.ts.to_pydatetime(), _f(r.caudal_m3s), _f(r.caudal_max_m3s), _f(r.altura_cm),
                       not validado, sha) for r in h.itertuples()],
                     conflicto="UPDATE:fuente, codigo, ts|caudal_m3s,caudal_max_m3s,altura_cm,provisorio,sha256")
        salida.append({"archivo": ruta.name, "estacion": cod, "horas": n, "desde": str(h["ts"].min()),
                       "hasta": str(h["ts"].max())})
    return salida


def _f(v):
    return None if pd.isna(v) else float(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("rutas", nargs="+", type=Path, help="archivos o carpetas")
    ap.add_argument("--codigo", help="código de la estación (nacional o BNA) si el archivo no lo dice")
    ap.add_argument("--validado", action="store_true", help="datos validados por la DGA (por defecto, provisorios)")
    a = ap.parse_args()
    rutas = [p for r in a.rutas for p in (sorted(x for x in r.iterdir() if x.suffix.lower() in (".csv", ".xlsx", ".xls"))
                                          if r.is_dir() else [r])]
    for r in cargar(rutas, a.codigo, a.validado):
        print(r)
    from central import historico
    print("Análisis histórico:", historico.analizar())


if __name__ == "__main__":
    main()
