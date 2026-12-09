"""Relieve de 30 m (Copernicus DEM GLO-30) para los perfiles de enlace, fuera de línea.

Fuente: Copernicus DEM GLO-30 (© DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, provisto bajo
COPERNICUS por la Unión Europea y la ESA; licencia de uso libre con atribución), teselas COG de 1° × 1° del bucket
público https://copernicus-dem-30m.s3.amazonaws.com. Se descargan una vez a datos/geo/glo30/ (el archivo guarda su
procedencia en datos/geo/glo30/procedencia.json con el SHA-256).

Leer las teselas necesita `tifffile` e `imagecodecs` (predictor de punto flotante). Son dependencias SOLO de esta
herramienta: la app y la simulación leen el resultado ya calculado (geo/red_<fase>.json).
"""
from __future__ import annotations

import hashlib
import json
import math
import urllib.request
from datetime import datetime, timezone

import numpy as np

import config as C

DIR = C.DATOS / "geo" / "glo30"
URL = "https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif"
ATRIBUCION = ("Copernicus DEM GLO-30 © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, "
              "provisto bajo COPERNICUS por la Unión Europea y la ESA")


def _nombre(lat_sur: int, lon_oeste: int) -> str:
    ns = f"{'S' if lat_sur < 0 else 'N'}{abs(lat_sur):02d}_00"
    ew = f"{'W' if lon_oeste < 0 else 'E'}{abs(lon_oeste):03d}_00"
    return f"Copernicus_DSM_COG_10_{ns}_{ew}_DEM"


def descargar(lat_sur: int, lon_oeste: int):
    DIR.mkdir(parents=True, exist_ok=True)
    n = _nombre(lat_sur, lon_oeste)
    ruta = DIR / f"{n}.tif"
    if not ruta.exists():
        with urllib.request.urlopen(URL.format(n=n), timeout=120) as r:
            ruta.write_bytes(r.read())
    proc_p = DIR / "procedencia.json"
    try:
        proc = json.loads(proc_p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        proc = {}
    if n not in proc:
        proc[n] = {"url": URL.format(n=n), "sha256": hashlib.sha256(ruta.read_bytes()).hexdigest(),
                   "descargado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "atribucion": ATRIBUCION}
        proc_p.write_text(json.dumps(proc, ensure_ascii=False, indent=1), encoding="utf-8")
    return ruta


class Relieve:
    """Cota del terreno (m) por interpolación bilineal en las teselas GLO-30 que hagan falta."""

    def __init__(self):
        self._teselas: dict[tuple[int, int], np.ndarray] = {}

    def _tesela(self, lat_sur: int, lon_oeste: int) -> np.ndarray:
        clave = (lat_sur, lon_oeste)
        if clave not in self._teselas:
            import tifffile                     # dependencia solo de la herramienta (ver arriba)
            self._teselas[clave] = tifffile.imread(descargar(lat_sur, lon_oeste)).astype(np.float32)
        return self._teselas[clave]

    def cota(self, lats, lons) -> np.ndarray:
        lats, lons = np.atleast_1d(np.asarray(lats, float)), np.atleast_1d(np.asarray(lons, float))
        out = np.empty(len(lats))
        for clave in {(math.floor(a), math.floor(o)) for a, o in zip(lats, lons)}:
            m = (np.floor(lats) == clave[0]) & (np.floor(lons) == clave[1])
            t = self._tesela(*clave)
            n_f, n_c = t.shape
            fil = (clave[0] + 1 - lats[m]) * (n_f)              # la fila 0 es el borde norte de la tesela
            col = (lons[m] - clave[1]) * (n_c)
            f0 = np.clip(np.floor(fil).astype(int), 0, n_f - 2)
            c0 = np.clip(np.floor(col).astype(int), 0, n_c - 2)
            df, dc = np.clip(fil - f0, 0, 1), np.clip(col - c0, 0, 1)
            out[m] = (t[f0, c0] * (1 - df) * (1 - dc) + t[f0 + 1, c0] * df * (1 - dc)
                      + t[f0, c0 + 1] * (1 - df) * dc + t[f0 + 1, c0 + 1] * df * dc)
        return out

    def maximos_locales(self, caja: tuple, celda_m: float = 300.0) -> list[tuple[float, float, float]]:
        """Cumbres del relieve dentro de caja=(sur, oeste, norte, este): máximos de cada celda de `celda_m` que son
        mayores que sus 8 vecinas. Devuelve (lat, lon, cota) de mayor a menor."""
        sur, oeste, norte, este = caja
        paso = celda_m / 111_000
        lats = np.arange(norte, sur, -paso)
        lons = np.arange(oeste, este, paso / math.cos(math.radians((sur + norte) / 2)))
        LA, LO = np.meshgrid(lats, lons, indexing="ij")
        z = self.cota(LA.ravel(), LO.ravel()).reshape(LA.shape)
        centro = z[1:-1, 1:-1]
        es_max = np.ones_like(centro, dtype=bool)
        for df in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if df or dc:
                    es_max &= centro > z[1 + df:z.shape[0] - 1 + df, 1 + dc:z.shape[1] - 1 + dc]
        f, c = np.nonzero(es_max)
        picos = [(float(LA[i + 1, j + 1]), float(LO[i + 1, j + 1]), float(centro[i, j])) for i, j in zip(f, c)]
        return sorted(picos, key=lambda p: -p[2])
