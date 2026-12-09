"""Reanálisis ERA5 en los eventos documentados: lluvia horaria e isoterma 0 °C estimada donde no hay estación.

  python -m herramientas.reanalisis        # escribe geo/reanalisis_eventos.json (lo muestra Datos y modelo → Análisis histórico)

Para cada evento de historico.evento (fecha y lugar) toma la serie horaria de ERA5 en ese punto, desde el día anterior
hasta el siguiente, y calcula:
  * la lluvia del día del evento y la del día anterior (hora de Chile), y la máxima en 1 h;
  * la isoterma 0 °C estimada: cota de la celda ERA5 + T2m / 6,5 °C·km⁻¹ (gradiente de la atmósfera estándar), con la
    temperatura media de las horas con lluvia (o del día, si no llovió). Es una aproximación: la isoterma real se mide
    con radiosondeo (Santo Domingo, Antofagasta) o se toma de los niveles de presión de ERA5 (Copernicus CDS);
  * la probabilidad de flujo de detritos del umbral regional de Mardones (2019, config.prob_flujo_regional), con la
    isoterma de referencia (2.500 m) y con la estimada. Con la estimada solo si ERA5 ve ≥ 10 mm (día + anterior) y la
    isoterma es de temporal (≤ 3.500 m): con la isoterma de un día seco de verano el término de isoterma sola daría
    probabilidades altas sin lluvia, fuera del rango con que se ajustó el umbral.

Lectura: ERA5 (≈ 9–31 km) suaviza la lluvia convectiva; si un evento documentado aparece con poca lluvia en ERA5, el
reanálisis no vio la celda (Los Maitenes 1992 y Paihuano 2006, tormentas convectivas: 0 y 4 mm en ERA5). Por eso la alerta decide con los sensores y el
reanálisis solo da contexto (isoterma, lluvia en cabeceras sin estación).

Fuente: ERA5 / ERA5-Land, Copernicus Climate Change Service (C3S), a través de la API histórica de Open-Meteo
(https://open-meteo.com, datos CC BY 4.0). La API gratuita es para uso no comercial: en la empresa se descarga ERA5
directamente desde el Copernicus Climate Data Store (licencia Copernicus, permite uso comercial con atribución).
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

import pandas as pd

import config as C

SALIDA = C.GEO / "reanalisis_eventos.json"   # versionado: la app lo lee sin Internet
CACHE = C.DATOS / "geo" / "era5"
API = "https://archive-api.open-meteo.com/v1/archive"
GRADIENTE_C_POR_M = 0.0065
LLUVIA_MIN_MM = 10.0          # bajo esto (día + anterior) ERA5 «no vio» la tormenta: no se aplica el umbral
ISOTERMA_MAX_M = 3500.0       # isotermas de días secos o de verano: fuera del rango de los temporales del umbral
ATRIBUCION = ("ERA5 (Copernicus Climate Change Service, C3S) vía la API histórica de Open-Meteo (CC BY 4.0, "
              "uso no comercial)")


def _serie(lat: float, lon: float, desde: date, hasta: date) -> tuple[pd.DataFrame, float]:
    """Serie horaria (hora de Chile) de lluvia y temperatura a 2 m, y la cota de la celda del modelo."""
    nombre = f"{lat:.3f}_{lon:.3f}_{desde}_{hasta}.json"
    ruta = CACHE / nombre
    if ruta.exists():
        d = json.loads(ruta.read_text(encoding="utf-8"))
    else:
        q = urllib.parse.urlencode({"latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}", "start_date": str(desde),
                                    "end_date": str(hasta), "hourly": "precipitation,temperature_2m",
                                    "timezone": "America/Santiago"})
        for k in range(4):
            try:
                with urllib.request.urlopen(f"{API}?{q}", timeout=60) as r:
                    d = json.loads(r.read().decode("utf-8"))
                break
            except Exception:                                  # noqa: BLE001 — servicio público: reintentar
                time.sleep(5 * (k + 1))
        else:
            raise RuntimeError("la API histórica de Open-Meteo no responde")
        CACHE.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(d), encoding="utf-8")
    h = d["hourly"]
    df = pd.DataFrame({"t": pd.to_datetime(h["time"]), "p": h["precipitation"], "temp": h["temperature_2m"]})
    return df, float(d.get("elevation", 0.0))


def evaluar(ev: dict) -> dict:
    f = pd.Timestamp(ev["fecha"]).date()
    s, cota = _serie(ev["lat"], ev["lon"], f - timedelta(days=1), f + timedelta(days=1))
    dia = s[s["t"].dt.date == f]
    ant = s[s["t"].dt.date == f - timedelta(days=1)]
    llueve = dia[dia["p"] > 0.1]
    t_media = float((llueve if not llueve.empty else dia)["temp"].mean())
    isoterma = cota + t_media / GRADIENTE_C_POR_M
    p_dia, p_ant = float(dia["p"].sum()), float(ant["p"].sum())
    ve_lluvia = p_dia + p_ant >= LLUVIA_MIN_MM
    fuera = isoterma > ISOTERMA_MAX_M
    return {"id": int(ev["id"]), "fecha": str(f), "lugar": ev["lugar"], "tipo": ev["tipo"],
            "cota_celda_m": round(cota), "lluvia_dia_mm": round(p_dia, 1), "lluvia_dia_anterior_mm": round(p_ant, 1),
            "max_1h_mm": round(float(dia["p"].max()), 1), "horas_con_lluvia": int(len(llueve)),
            "t2m_lluvia_c": round(t_media, 1), "isoterma_estimada_m": round(isoterma, -1),
            "prob_mardones_ref": round(float(C.prob_flujo_regional(p_dia, p_ant)), 3),
            "era5_ve_lluvia": bool(ve_lluvia), "isoterma_fuera_de_rango": bool(fuera),
            # solo con lluvia en ERA5 y una isoterma de temporal: si no, el umbral se aplicaría fuera de su calibración
            "prob_mardones_era5": round(float(C.prob_flujo_regional(p_dia, p_ant, isoterma)), 3)
            if ve_lluvia and not fuera else None}


def generar() -> dict:
    from comun import almacen
    eventos = almacen.consultar("SELECT id, fecha, lugar, lat, lon, tipo FROM historico.evento ORDER BY fecha")
    filas, errores = [], []
    for ev in eventos.to_dict("records"):
        if pd.isna(ev["lat"]) or pd.Timestamp(ev["fecha"]).date() < date(1940, 1, 1):
            continue
        try:
            filas.append(evaluar(ev))
        except (RuntimeError, KeyError, ValueError) as e:
            errores.append({"id": int(ev["id"]), "error": str(e)})
    out = {"generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "eventos": filas, "errores": errores,
           "metodo": "ERA5 horario en el punto del evento; isoterma = cota de la celda + T2m/6,5 °C·km⁻¹; "
                     "probabilidad del umbral de Mardones (2019) con la isoterma de referencia y con la estimada.",
           "fuentes": [ATRIBUCION, C.UMBRAL_REGIONAL["fuente"]]}
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def leer() -> dict:
    try:
        return json.loads(SALIDA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


if __name__ == "__main__":
    r = generar()
    for e in r["eventos"]:
        print(f"{e['fecha']} {e['lugar'][:38]:<38} día {e['lluvia_dia_mm']:>5} mm · ant. {e['lluvia_dia_anterior_mm']:>5} · "
              f"máx 1 h {e['max_1h_mm']:>4} · isoterma ≈ {e['isoterma_estimada_m']:.0f} m · P(ref) {e['prob_mardones_ref']:.2f}"
              f" → P(ERA5) " + (f"{e['prob_mardones_era5']:.2f}" if e["prob_mardones_era5"] is not None else
                                  "— (ERA5 no ve la lluvia)" if not e["era5_ve_lluvia"] else "— (isoterma fuera de rango)"))
    for e in r["errores"]:
        print("✗", e)
