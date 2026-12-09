"""Historiales de lluvia para ENTRENAR el modelo (no se usan en tiempo real).

El sistema en operación no recibe información externa: decide con lo que miden sus nodos. Pero el modelo de predicción
se entrena con historiales (diagnóstico p. 10, OE5): aquí, las series horarias de lluvia de CEAZA-Met de las tormentas
documentadas de la Región de Coquimbo. Cada par (evento, estación) con lluvia suficiente es un hietograma real que
simulacion/escenario.py inserta en la historia de entrenamiento, junto a las tormentas sintéticas.

  python -m herramientas.historial_lluvia            # descarga lo que falte (servicio público de CEAZA-Met) y resume
  python -m herramientas.historial_lluvia --sin-red  # solo lo que ya está en la caché (datos/eventos_reales/)

Limitación: CEAZA-Met mide lluvia, no el nivel de las quebradas. El nivel de esas tormentas lo calcula el modelo
hidrológico del simulador; la DGA (caudal horario) permitiría calibrarlo cuando se obtenga (docs/FUENTES_OFICIALES.md).
"""
from __future__ import annotations

import argparse
import csv
import io
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import numpy as np

import config as C

CACHE = C.DATOS / "eventos_reales"
WS = "http://www.ceazamet.cl/ws/pop_ws.php"
TZ_CEAZA = timezone(timedelta(hours=-4))        # el servicio entrega la hora en GMT-4
LLUVIA_MIN_MM = 10.0                            # un hietograma con menos lluvia no aporta crecidas

# Estaciones CEAZA-Met de la región (código: nombre, lat, lon, cota m)
ESTACIONES = {
    "6": ("Vicuña", -30.0383, -70.6966, 634), "8": ("Pisco Elqui", -30.1290, -70.4947, 1240),
    "LSC": ("La Serena [CEAZA]", -29.9150, -71.2422, 90), "CGR": ("La Serena [Cerro Grande]", -29.9385, -71.2235, 513),
    "ANDA": ("Andacollo [Collowara]", -30.2487, -71.0653, 1281), "TLH": ("Ovalle [Talhuén]", -30.5920, -71.2480, 292),
    "LVD": ("Hurtado [Lavaderos]", -30.3093, -70.6256, 1462), "INILLA": ("Illapel", -31.6481, -71.1969, 275),
}

# Tormentas documentadas (días completos, hora de Chile)
EVENTOS = [
    {"id": "2015-03", "nombre": "Núcleo frío de marzo de 2015", "desde": "2015-03-23", "hasta": "2015-03-27",
     "estaciones": ["6", "8", "LVD", "CGR", "ANDA"]},
    {"id": "2017-05", "nombre": "Sistema frontal de mayo de 2017", "desde": "2017-05-10", "hasta": "2017-05-14",
     "estaciones": ["LSC", "CGR", "TLH", "ANDA", "6", "LVD"]},
    {"id": "2026-07", "nombre": "Temporal de julio de 2026", "desde": "2026-07-15", "hasta": "2026-07-21",
     "estaciones": ["LSC", "CGR", "TLH", "ANDA", "6", "INILLA", "LVD"]},
]


def _get(params: dict, cache: str, red: bool) -> str | None:
    ruta = CACHE / cache
    if ruta.exists():
        return ruta.read_text(encoding="utf-8")
    if not red:
        return None
    q = WS + "?" + urllib.parse.urlencode(params, safe=",:")
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": "edgeiot-tesis/1.0"}), timeout=60) as r:
                txt = r.read().decode("utf-8", "replace")
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(txt, encoding="utf-8")
            return txt
        except Exception:
            time.sleep(2 * (k + 1))
    return None


def sensor_lluvia(e_cod: str, red: bool) -> str | None:
    """Código del sensor de precipitación de una estación."""
    txt = _get({"fn": "GetListaSensores", "p_cod": "ceazamet", "e_cod": e_cod}, f"sensores_{e_cod}.csv", red) or ""
    for fila in csv.reader(io.StringIO("\n".join(l for l in txt.splitlines() if l and not l.startswith("#")))):
        if len(fila) >= 5 and fila[2] == "Precipitación":
            return fila[1]
    return None


def serie_horaria(s_cod: str, desde: str, hasta: str, red: bool) -> dict[float, float]:
    """{epoch UTC: mm en la hora}. El servicio entrega como máximo 24 filas horarias por consulta: día por día."""
    d0, d1 = datetime.fromisoformat(desde), datetime.fromisoformat(hasta)
    out = {}
    while d0 <= d1:
        dia = d0.strftime("%Y-%m-%d")
        txt = _get({"fn": "GetSerieSensor", "p_cod": "ceazamet", "s_cod": s_cod, "fecha_inicio": dia, "fecha_fin": dia,
                    "interv": "hora"}, f"serie_{s_cod}_{dia}.csv", red) or ""
        for l in txt.splitlines():
            if l.startswith("#") or not l.strip():
                continue
            p = l.split(",")
            try:
                out[datetime.strptime(p[1], "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ_CEAZA).timestamp()] = float(p[3])
            except (ValueError, IndexError):
                continue
        d0 += timedelta(days=1)
    return out


def tormentas_historicas(red: bool = False) -> list[dict]:
    """Hietogramas reales: [{"evento", "estacion", "mm_h": array horario recortado a la tormenta, "total_mm"}]."""
    salida = []
    for ev in EVENTOS:
        for e in ev["estaciones"]:
            s = sensor_lluvia(e, red)
            if not s:
                continue
            serie = serie_horaria(s, ev["desde"], ev["hasta"], red)
            if not serie:
                continue
            t = np.array(sorted(serie))
            v = np.clip(np.nan_to_num(np.array([serie[k] for k in t])), 0, None)
            # serie continua por hora (las horas faltantes cuentan como secas)
            horas = ((t - t[0]) // 3600).astype(int)
            mm = np.zeros(horas.max() + 1)
            mm[horas] = v
            if mm.sum() < LLUVIA_MIN_MM:
                continue
            con = np.flatnonzero(mm > 0)
            mm = mm[max(con[0] - 2, 0): con[-1] + 3]                # la tormenta con 2 h secas a cada lado
            salida.append({"evento": ev["id"], "estacion": e, "nombre": ESTACIONES[e][0], "mm_h": mm,
                           "total_mm": float(mm.sum()), "pico_mm_h": float(mm.max())})
    return salida


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sin-red", action="store_true")
    a = ap.parse_args()
    ts = tormentas_historicas(red=not a.sin_red)
    for x in ts:
        print(f"{x['evento']} {x['nombre']:<28} {x['total_mm']:6.1f} mm en {len(x['mm_h']):3d} h, pico {x['pico_mm_h']:4.1f} mm/h")
    print(f"{len(ts)} hietogramas reales para el entrenamiento")


if __name__ == "__main__":
    main()
