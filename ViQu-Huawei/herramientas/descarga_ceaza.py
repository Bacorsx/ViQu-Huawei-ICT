"""Descarga completa de la lluvia de CEAZA-Met (docs/DATOS_MODELO.md §4A): todas las estaciones de la Región de Coquimbo.

  python -m herramientas.descarga_ceaza                 # descarga lo que falte (reanudable) y lo carga en la base
  python -m herramientas.descarga_ceaza --solo-cargar   # solo carga en la base lo que ya está en la caché
  python -m herramientas.descarga_ceaza --estado        # avance

Pasos, por estación (lista de GetListaEstaciones, provincias 041 Elqui, 042 Choapa y 043 Limarí):
  1. sensor de precipitación (GetListaSensores);
  2. totales MENSUALES desde ANIO_DESDE (el servicio entrega 24 filas por consulta: bloques de 24 meses);
  3. serie DIARIA solo de los meses con lluvia ≥ UMBRAL_MES_MM (dos consultas por mes);
  4. serie HORARIA solo de los días con lluvia ≥ UMBRAL_DIA_MM (una consulta por día).
Se descargan TRABAJADORES estaciones a la vez (el servicio tarda ~5 s por respuesta), con un máximo de una consulta
por segundo en total.
Cada respuesta queda tal cual en datos/ceaza/ (caché: una segunda pasada no vuelve a consultar) y se carga en el
esquema `historico` de PostgreSQL (central/sql/020_historico.sql) con su procedencia (SHA-256 del archivo).

Cortesía con el servicio público: una consulta por segundo como máximo y reintentos con espera creciente. Los datos
son de CEAZA (www.ceazamet.cl): citarlos como «Datos provistos por CEAZA a través del sistema CEAZA-Met» y revisar sus
condiciones de uso.
"""
from __future__ import annotations

import argparse
import threading
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

import config as C

WS = "http://www.ceazamet.cl/ws/pop_ws.php"
DIR = C.DATOS / "ceaza"
ESTADO = DIR / "estado.json"
PROVINCIAS = ("041", "042", "043")          # Elqui, Choapa, Limarí
ANIO_DESDE = 2004
UMBRAL_DIA_MM = 5.0
UMBRAL_MES_MM = 5.0
TRABAJADORES = 4
PAUSA_S = 1.0
TZ_CEAZA = timezone(timedelta(hours=-4))    # el servicio entrega la hora en GMT-4
_ultima = [0.0]
_turno = threading.Lock()
_escribe = threading.Lock()
_cuenta = {"consultas": 0, "cache": 0, "errores": 0}


def _get(params: dict, ruta, red: bool = True) -> str | None:
    """Respuesta del servicio, desde la caché si ya se pidió. None si no hay red o falló."""
    if ruta.exists():
        _cuenta["cache"] += 1
        return ruta.read_text(encoding="utf-8")
    if not red:
        return None
    url = WS + "?" + urllib.parse.urlencode(params, safe=",:")
    for k in range(5):
        with _turno:                                       # una consulta por segundo entre todos los hilos
            espera = PAUSA_S - (time.time() - _ultima[0])
            if espera > 0:
                time.sleep(espera)
            _ultima[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "edgeiot-tesis-inacap/1.0 (investigacion academica)"})
            with urllib.request.urlopen(req, timeout=90) as r:
                txt = r.read().decode("utf-8", "replace")
            if not txt.startswith("#"):
                raise ValueError("respuesta inesperada")
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(txt, encoding="utf-8")
            _cuenta["consultas"] += 1
            return txt
        except Exception:                                  # noqa: BLE001 — se reintenta
            _cuenta["errores"] += 1
            time.sleep(5 * 2 ** k)
    return None


def _filas(txt: str | None) -> list[list[str]]:
    return [l.split(",") for l in (txt or "").splitlines() if l.strip() and not l.startswith("#")]


def estaciones(red: bool = True) -> list[dict]:
    txt = _get({"fn": "GetListaEstaciones", "p_cod": "ceazamet"}, DIR / "estaciones.csv", red)
    out = []
    for f in _filas(txt):
        if len(f) >= 7 and f[6] in PROVINCIAS:
            out.append({"codigo": f[4], "nombre": f[5], "lat": float(f[0]), "lon": float(f[1]),
                        "cota_m": float(f[2] or 0), "ultima_lectura": f[3], "provincia": f[6]})
    return out


def sensor_lluvia(e_cod: str, red: bool = True) -> str | None:
    for f in _filas(_get({"fn": "GetListaSensores", "p_cod": "ceazamet", "e_cod": e_cod},
                         DIR / "sensores" / f"{e_cod}.csv", red)):
        if len(f) >= 3 and f[2] == "Precipitación":
            return f[1]
    return None


def _serie(s_cod: str, d0: date, d1: date, interv: str, ruta, red: bool) -> list[list[str]]:
    p = {"fn": "GetSerieSensor", "p_cod": "ceazamet", "s_cod": s_cod, "fecha_inicio": d0.isoformat(),
         "fecha_fin": d1.isoformat(), "interv": interv}
    return _filas(_get(p, ruta, red))


def mensual(s_cod: str, red: bool) -> dict[str, float]:
    """{AAAA-MM: mm del mes} desde ANIO_DESDE (solo meses con dato)."""
    out, a, hoy = {}, ANIO_DESDE, date.today()
    while a <= hoy.year:
        fin = min(date(a + 1, 12, 31), hoy)
        for f in _serie(s_cod, date(a, 1, 1), fin, "mes", DIR / "mensual" / s_cod / f"{a}.csv", red):
            try:
                if f[5] not in ("0", ""):
                    out[f[1][:7]] = float(f[3])
            except (ValueError, IndexError):
                continue
        a += 2
    return out


def diaria(s_cod: str, meses: list[str], red: bool) -> dict[str, float]:
    """{AAAA-MM-DD: mm del día} de los meses indicados (solo días con dato)."""
    out, ayer = {}, date.today() - timedelta(days=1)
    for m in meses:
        d0 = date.fromisoformat(m + "-01")
        ultimo = (d0.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        for a, b in ((d0, d0 + timedelta(days=23)), (d0 + timedelta(days=24), ultimo)):
            b = min(b, ayer)
            if a > b:
                continue
            for f in _serie(s_cod, a, b, "dia", DIR / "diaria" / s_cod / f"{a.isoformat()}.csv", red):
                try:
                    if f[5] not in ("0", ""):
                        out[f[1][:10]] = float(f[3])
                except (ValueError, IndexError):
                    continue
    return out


def horaria(s_cod: str, dia: str, red: bool) -> dict[str, float]:
    """{AAAA-MM-DD HH:MM (GMT-4): mm de la hora} de un día."""
    d = date.fromisoformat(dia)
    out = {}
    for f in _serie(s_cod, d, d, "hora", DIR / "horaria" / s_cod / f"{dia}.csv", red):
        try:
            out[f[1][:16]] = float(f[3])
        except (ValueError, IndexError):
            continue
    return out


def _estado(**k) -> None:
    with _escribe:
        DIR.mkdir(parents=True, exist_ok=True)
        try:
            e = json.loads(ESTADO.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            e = {}
        e.update(k, **_cuenta, actualizado=datetime.now().isoformat(timespec="seconds"))
        ESTADO.write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")


def _estacion(e: dict, red: bool) -> dict:
    s = sensor_lluvia(e["codigo"], red)
    if not s:
        return {"sensor": None}
    meses = mensual(s, red)
    if not meses:
        return {"sensor": s, "meses": 0}
    humedos = sorted(m for m, mm in meses.items() if mm >= UMBRAL_MES_MM)
    dias = diaria(s, humedos, red)
    lluviosos = sorted(d for d, mm in dias.items() if mm >= UMBRAL_DIA_MM)
    for d in lluviosos:
        horaria(s, d, red)
    return {"sensor": s, "desde": min(meses), "meses": len(meses), "meses_lluvia": len(humedos),
            "dias_lluvia": len(lluviosos), "mm_total": round(sum(meses.values()), 1)}


def descargar(red: bool = True) -> dict:
    est = estaciones(red)
    resumen = {}
    _estado(estaciones=len(est), terminadas=0, fase="descargando", terminado=False)

    def una(e):
        r = _estacion(e, red)
        resumen[e["codigo"]] = r
        _estado(terminadas=len(resumen), ultima=f"{e['nombre']} ({e['codigo']})", resumen=resumen)
        return r

    with ThreadPoolExecutor(TRABAJADORES) as ex:
        list(ex.map(una, est))
    _estado(fase="descarga terminada", terminado=True)
    return resumen


def _sha(ruta) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def cargar() -> dict:
    """Lo que está en la caché → esquema historico de PostgreSQL (idempotente)."""
    from comun import almacen as A
    A.migrar()
    est = estaciones(red=False)
    A.copiar("historico.estacion", ["fuente", "codigo", "nombre", "lat", "lon", "cota_m", "institucion", "variables"],
             [("ceazamet", e["codigo"], e["nombre"], e["lat"], e["lon"], e["cota_m"], "CEAZA", "precipitación")
              for e in est], conflicto="UPDATE:fuente, codigo|nombre,lat,lon,cota_m")
    n_d = n_h = 0
    for e in est:
        s = sensor_lluvia(e["codigo"], red=False)
        if not s:
            continue
        filas_d, filas_h, proc = [], [], []
        for carpeta, lista, hora in ((DIR / "diaria" / s, filas_d, False), (DIR / "horaria" / s, filas_h, True)):
            if not carpeta.exists():
                continue
            for ruta in sorted(carpeta.glob("*.csv")):
                sha = _sha(ruta)
                proc.append((sha, "ceazamet", f"{WS}?fn=GetSerieSensor&s_cod={s} ({ruta.name})", "CEAZA-Met: citar la fuente",
                             datetime.fromtimestamp(ruta.stat().st_mtime, timezone.utc)))
                for f in _filas(ruta.read_text(encoding="utf-8")):
                    try:
                        if f[5] in ("0", ""):
                            continue
                        if hora:
                            ts = datetime.strptime(f[1][:16], "%Y-%m-%d %H:%M").replace(tzinfo=TZ_CEAZA)
                            lista.append(("ceazamet", e["codigo"], ts, float(f[3]), int(float(f[5])), sha))
                        else:
                            lista.append(("ceazamet", e["codigo"], date.fromisoformat(f[1][:10]), float(f[3]),
                                          int(float(f[5])), sha))
                    except (ValueError, IndexError):
                        continue
        filas_m = []                                   # totales mensuales: dicen qué años están completos (Gumbel)
        for ruta in sorted((DIR / "mensual" / s).glob("*.csv")) if (DIR / "mensual" / s).exists() else []:
            for f in _filas(ruta.read_text(encoding="utf-8")):
                try:
                    if f[5] not in ("0", ""):
                        filas_m.append(("ceazamet", e["codigo"], date.fromisoformat(f[1][:7] + "-01"), float(f[3]),
                                        int(float(f[5]))))
                except (ValueError, IndexError):
                    continue
        A.copiar("historico.lluvia_mensual", ["fuente", "codigo", "mes", "mm", "completitud_pct"], filas_m,
                 conflicto="UPDATE:fuente, codigo, mes|mm,completitud_pct")
        A.copiar("historico.procedencia", ["sha256", "fuente", "origen", "licencia", "descargado"], proc)
        n_d += A.copiar("historico.lluvia_diaria", ["fuente", "codigo", "dia", "mm", "completitud_pct", "sha256"], filas_d)
        n_h += A.copiar("historico.lluvia_horaria", ["fuente", "codigo", "ts", "mm", "completitud_pct", "sha256"], filas_h)
    return {"estaciones": len(est), "dias_nuevos": n_d, "horas_nuevas": n_h}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--solo-cargar", action="store_true")
    ap.add_argument("--estado", action="store_true")
    a = ap.parse_args()
    if a.estado:
        print(ESTADO.read_text(encoding="utf-8") if ESTADO.exists() else "sin descargas")
        return
    if not a.solo_cargar:
        r = descargar()
        print(json.dumps(r, ensure_ascii=False, indent=1))
    from comun import almacen
    if almacen.disponible():
        print("Carga en la base:", cargar())
        from central import historico                # el programa analiza lo descargado (capa 2 → «Análisis histórico»)
        print("Análisis histórico:", historico.analizar())
    else:
        print("Sin PostgreSQL: los datos quedan en la caché (datos/ceaza/); cargarlos con --solo-cargar.")


if __name__ == "__main__":
    main()
