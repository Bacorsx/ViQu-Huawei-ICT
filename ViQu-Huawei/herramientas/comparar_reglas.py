"""¿Qué agrega el pronóstico del modelo de borde a las reglas fijas? Comparación por crecida, con la MISMA ejecución
de la validación anidada que da las cifras del formulario (revisión técnica del 2026-12-15, prueba 02).

Para cada serie (bloque de eventos × sensor) de la tabla del paquete:
  - cruce del rojo: primer instante con nivel ≥ ALERTA["rojo"]["nivel_cm"] (lo que se quiere anticipar);
  - reglas solas: el semáforo de comun/reglas.evaluar con lo que mide el propio sensor (nivel, subida en 15 min,
    lluvia en 1 h, vibración). Se mide desde cuándo está en ROJO, y en AMARILLO o más, sin interrupción hasta el cruce;
  - pronóstico: la alarma «rojo pronosticado a 15–60 min» de la validación anidada (umbral elegido sin ver el pliegue);
  - reglas + pronóstico: lo que el gateway muestra al operador (el pronóstico se suma como aviso, no cambia la regla).
En las series SIN rojo se cuentan falsas alarmas sostenidas (≥ 3 instantes seguidos), igual que en central/modelo_borde.
También explica las series que el pronóstico no anticipó (subida máxima en 15 min, pronóstico máximo frente al umbral).

    python -m herramientas.comparar_reglas [--datos paquete/datos/borde_export/borde_entrenamiento.parquet]

Escribe datos/modelos/borde/comparacion_reglas.json (o en EDGE_MODELOS) y no toca el modelo publicado. Nivel simulado
con lluvia real de CEAZA-Met: no son resultados de terreno.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd

import config as C
from central import modelo_borde as MB
from comun.reglas import evaluar

SOSTENIDA = 3  # instantes seguidos para contar una falsa alarma (igual que _metricas_por_evento)


def _inicio_continuo(activo: np.ndarray, i_r: int) -> int | None:
    """Primer índice de la racha de `activo` que llega sin cortes hasta el cruce i_r (None si no está activo justo antes
    ni en el cruce). Se cuenta la racha que termina en i_r - 1, o en i_r si recién se enciende ahí."""
    if i_r > 0 and activo[i_r - 1]:
        i = i_r - 1
    elif activo[i_r]:
        return i_r
    else:
        return None
    while i > 0 and activo[i - 1]:
        i -= 1
    return i


def _racha_max(a: np.ndarray) -> int:
    return max((len(x) for x in "".join("1" if v else "0" for v in a).split("0")), default=0)


def comparar(df: pd.DataFrame, r: dict) -> dict:
    rojo_cm = C.ALERTA["rojo"]["nivel_cm"]
    alarmas = r["detalle"]["alarmas"]
    pron = np.zeros(len(df), bool)
    for m, a in alarmas.items():
        if m <= 60:
            pron |= a
    estados = [evaluar(n, s, l, vib_nivel=int(v))[0] for n, s, l, v in
               zip(df["nivel_cm"], df["subida_15min_cm"], df["lluvia_1h_mm"], df["vib_nivel"].fillna(0))]
    estados = np.array(estados)
    d = pd.DataFrame({"g": df["bloque"].to_numpy(), "n": df["node_id"].to_numpy(),
                      "ts": pd.to_datetime(df["ts"], utc=True), "nivel": df["nivel_cm"].to_numpy(float),
                      "subida": df["subida_15min_cm"].to_numpy(float), "lluvia1h": df["lluvia_1h_mm"].to_numpy(float),
                      "r_rojo": estados == "ROJO", "r_amar": np.isin(estados, ["AMARILLO", "ROJO"]),
                      "pron": pron})
    hz = sorted(alarmas)
    for j, m in enumerate(hz):
        d[f"p{m}"] = r["detalle"]["pronostico_cm"][:, j]
    metodos = {"reglas_rojo": "r_rojo", "reglas_amarillo_o_mas": "r_amar", "pronostico": "pron"}
    series, falsas = [], {k: 0 for k in [*metodos, "reglas_rojo_mas_pronostico"]}
    sin_rojo = 0
    for (g, n), s in d.groupby(["g", "n"], sort=False):
        s = s.sort_values("ts").reset_index(drop=True)
        s["comb"] = s["r_rojo"] | s["pron"]
        rojo = s["nivel"].to_numpy() >= rojo_cm
        if not rojo.any():
            sin_rojo += 1
            for k, col in [*metodos.items(), ("reglas_rojo_mas_pronostico", "comb")]:
                falsas[k] += _racha_max(s[col].to_numpy()) >= SOSTENIDA
            continue
        i_r = int(np.argmax(rojo))
        t_r = s["ts"].iloc[i_r]
        fila = {"bloque": int(g), "sensor": int(n), "cruce_rojo": t_r.isoformat()}
        for k, col in [*metodos.items(), ("reglas_rojo_mas_pronostico", "comb")]:
            i = _inicio_continuo(s[col].to_numpy(), i_r)
            fila[f"{k}_min_antes"] = None if i is None else round((t_r - s["ts"].iloc[i]).total_seconds() / 60, 1)
        # por qué el pronóstico no se adelantó: cuán brusca fue la subida y cuánto llegó a pronosticar antes del cruce
        antes = s.iloc[max(0, i_r - 24):i_r]          # las 2 h previas (lecturas cada 5 min)
        fila["subida_max_15min_cm_2h_antes"] = round(float(antes["subida"].max()), 1) if len(antes) else None
        fila["nivel_30min_antes_cm"] = round(float(s["nivel"].iloc[max(0, i_r - 6)]), 1)
        fila["lluvia_1h_max_2h_antes_mm"] = round(float(antes["lluvia1h"].max()), 1) if len(antes) else None
        fila["pronostico_max_2h_antes_cm"] = {f"{m}min": round(float(antes[f"p{m}"].max()), 1) if len(antes) else None
                                              for m in hz if m <= 60}
        series.append(fila)

    def resumen(k):
        v = [x[f"{k}_min_antes"] for x in series]
        antes = [x for x in v if x is not None and x > 0]
        return {"series_con_aviso_previo": len(antes), "series_con_rojo": len(series),
                "mediana_min_antes": round(float(np.median(antes)), 1) if antes else None,
                "en_el_cruce_o_tarde": sum(1 for x in v if x == 0), "sin_aviso": sum(1 for x in v if x is None),
                "series_sin_rojo_con_falsa_alarma": falsas[k], "series_sin_rojo": sin_rojo}

    return {"por_metodo": {k: resumen(k) for k in [*metodos, "reglas_rojo_mas_pronostico"]}, "series": series}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default="paquete/datos/borde_export/borde_entrenamiento.parquet")
    a = ap.parse_args()
    df = pd.read_parquet(a.datos).reset_index(drop=True)
    print(f"# python -m herramientas.comparar_reglas --datos {a.datos}")
    try:
        version = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                                 cwd=Path(__file__).resolve().parent).stdout.strip() or "sin git"
    except OSError:
        version = "sin git"
    print(f"# {pd.Timestamp.now(tz='America/Santiago').isoformat(timespec='seconds')} · Python "
          f"{platform.python_version()} · código {version} · {len(df)} filas")
    t0 = time.time()
    r = MB.validar_anidado(df, motor="sklearn", detalle=True)
    c = comparar(df, r)
    for k, v in c["por_metodo"].items():
        print(f"  {k:<28} aviso previo en {v['series_con_aviso_previo']}/{v['series_con_rojo']} series "
              f"(mediana {v['mediana_min_antes']} min) · en el cruce {v['en_el_cruce_o_tarde']} · sin aviso "
              f"{v['sin_aviso']} · falsas alarmas {v['series_sin_rojo_con_falsa_alarma']}/{v['series_sin_rojo']}")
    for x in c["series"]:
        print(f"  serie bloque {x['bloque']} sensor {x['sensor']}: reglas rojo {x['reglas_rojo_min_antes']} min, "
              f"amarillo {x['reglas_amarillo_o_mas_min_antes']} min, pronóstico {x['pronostico_min_antes']} min · "
              f"subida máx {x['subida_max_15min_cm_2h_antes']} cm/15 min · pronóstico máx "
              f"{x['pronostico_max_2h_antes_cm']}")
    out = {"calculado": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "codigo": version,
           "datos": a.datos, "filas": len(df), "motor": r["motor"], "validacion": r["validacion"],
           "metricas_anidada": r["metricas"], "por_evento_anidada": r["por_evento"], **c,
           "nota": "Nivel simulado con lluvia real de CEAZA-Met (2004–2026); 3 crecidas simuladas × 2 sensores. "
                   "Pocas crecidas: leer cada serie, no solo la mediana."}
    d = Path(os.environ.get("EDGE_MODELOS") or C.DATOS / "modelos" / "borde")
    d.mkdir(parents=True, exist_ok=True)
    (d / "comparacion_reglas.json").write_text(json.dumps(out, indent=2, ensure_ascii=False, default=float), "utf-8")
    print(f"  → {d / 'comparacion_reglas.json'} · {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
