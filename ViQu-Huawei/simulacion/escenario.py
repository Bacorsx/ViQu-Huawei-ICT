"""Escenario físico ("verdad de terreno") común a toda la simulación.

Genera por minuto el nivel, la lluvia, la humedad del suelo, la temperatura,
la radiación solar, la vibración del suelo y el infrasonido en cada sitio. Lo usan:
  * los nodos con firmware real en PC (HalSim lee un CSV por nodo),
  * el simulador por lotes de 180 días (historia para entrenar el modelo),
  * la validación (comparar lo medido y filtrado contra lo real).

Cuando una tormenta supera el umbral de intensidad con el suelo cargado, se forma
un flujo de detritos: su frente se suma al nivel y su ruido a la vibración y al
infrasonido desde decenas de minutos antes de que llegue al sensor.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import config as C
from simulacion import hidrologia as H

# N01 cabecera y N03 salida de la misma quebrada: la salida suma su tramo propio (área menor) y lo que baja de la cabecera
PARAMS_SITIO = {1: dict(factor=0.6, desfase=0, area=1.8, base=3.0, k=2.5),
                3: dict(factor=0.5, desfase=10, area=1.3, base=5.0, k=3.5)}
# otras quebradas (fase «zona», ubicación ILUSTRATIVA): mismos parámetros que la cabecera o la salida del piloto
for _nid, _n in C.NODOS_BASE.items():
    if _n["rol"] == "sensor" and _nid not in PARAMS_SITIO:
        PARAMS_SITIO[_nid] = dict(PARAMS_SITIO[1 if _n.get("posicion") == "cabecera" else 3])
DIR = C.DATOS / "escenarios"


def _aguas_arriba(nid: int):
    """Sensor inmediatamente aguas arriba en la misma quebrada (None si es la cabecera o está solo)."""
    n = C.NODOS_BASE[nid]
    previos = [k for k, v in C.NODOS_BASE.items() if v.get("quebrada") == n.get("quebrada") and v.get("orden", 0) < n.get("orden", 0)]
    return max(previos, key=lambda k: C.NODOS_BASE[k]["orden"]) if previos else None


def colocar_historicas(inicio_ts: pd.Timestamp, dias: int, historicas: list[dict], seco_h: int | None = None) -> tuple[list, int]:
    """Pone los hietogramas reales después de los `dias` sintéticos, separados por `seco_h` horas secas.
    Devuelve (colocadas, días totales)."""
    seco_h = C.HISTORICO["seco_entre_h"] if seco_h is None else seco_h
    t, colocadas = inicio_ts + pd.Timedelta(days=dias) + pd.Timedelta(hours=seco_h), []
    for h in historicas:
        colocadas.append({"inicio": t, "mm_h": h["mm_h"], "evento": h["evento"], "estacion": h["estacion"],
                          "total_mm": h["total_mm"], "con_evento": bool(h.get("con_evento", False)),
                          "km": h.get("km"), "representatividad": h.get("representatividad", "desconocida")})
        t += pd.Timedelta(hours=len(h["mm_h"]) + seco_h)
    total = int(np.ceil((t - inicio_ts) / pd.Timedelta(days=1)))
    return colocadas, max(total, dias)


def generar(inicio: str = "2000-04-15", dias: int = 180, semilla: int = 7, historicos: bool = True) -> pd.DataFrame:
    """Historia de entrenamiento: `dias` con tormentas sintéticas y, a continuación, tormentas reales de CEAZA-Met.

    Las reales salen del análisis histórico de la base (central/historico.py: una por evento regional, de la estación
    más cercana al piloto, 2004–2026). Sin base o sin esquema historico, se usan los 16 hietogramas de la caché de
    herramientas/historial_lluvia.py."""
    rng = np.random.default_rng(semilla)
    t0 = pd.Timestamp(inicio, tz="UTC")
    colocadas = []
    if historicos:
        from central.historico import tormentas_reales
        reales = tormentas_reales()
        if not reales:
            from herramientas.historial_lluvia import tormentas_historicas
            reales = tormentas_historicas(red=False)
        colocadas, total = colocar_historicas(t0, dias, reales)
    else:
        total = dias
    indice = pd.date_range(inicio, periods=total * 24 * 60, freq="min", tz="UTC")
    tormentas = H.generar_tormentas(indice[0], dias, rng)
    return _construir(indice, tormentas, colocadas, rng)


# situación de la corrida en vivo → tormenta (inicio desde el arranque en h, duración h, pico mm/h)
SITUACIONES = {
    "seco": {"nombre": "Tiempo seco", "tormenta": None,
             "texto": "Sin lluvia: la quebrada en su caudal base. Sirve para ver la red y la energía en calma."},
    "lluvia": {"nombre": "Lluvia moderada", "tormenta": (1.0, 10.0, 10.0),
               "texto": "Un frente de 10 h con hasta 10 mm/h: el nivel sube y aparece el amarillo, sin aluvión."},
    "tormenta": {"nombre": "Tormenta con aluvión", "tormenta": (1.0, 12.0, 22.0),
                 "texto": "Un frente de 12 h con ráfagas de hasta 22 mm/h sobre suelo que se va cargando: unas 7 h "
                          "después del arranque se forma un flujo de detritos en la cabecera que baja hasta la salida."},
}


MODOS = {
    "escenario": ("Escenario de práctica", "Clima elegido (seco, lluvia o tormenta) a la hora de hoy, a la velocidad que quieras."),
    "real": ("1:1 con la realidad (CEAZA en vivo)", "Hora real y lluvia real: cada 10 min se lee CEAZA-Met y el nivel de "
             "la quebrada se calcula con esa lluvia. Corre a ×1."),
    "catastrofe": ("Catástrofe documentada", "Lluvia real de un evento pasado, paso a paso, con la cronología de lo "
                   "que ocurrió y sus fuentes."),
}
ANTECEDENTE_H = 72          # horas que se simulan antes del inicio para que el suelo llegue cargado como estaba


def lluvias_sitios(indice: pd.DatetimeIndex, tormentas: list, colocadas: list, rng) -> dict[int, np.ndarray]:
    """Lluvia (mm/h por minuto) en cada sitio sensor: sintética y/o real, con su factor espacial y desfase."""
    out = {}
    for nid, p in PARAMS_SITIO.items():
        ll = H.serie_lluvia(indice, tormentas, rng, p["factor"], p["desfase"]) if tormentas else np.zeros(len(indice))
        out[nid] = ll + H.serie_lluvia_historica(indice, colocadas, rng, p["factor"], p["desfase"])
    return out


def generar_vivo(inicio: pd.Timestamp, horas: float = 48, situacion: str = "tormenta", semilla: int = 23,
                 modo: str = "escenario", evento: str | None = None, terreno: dict | None = None,
                 clima: dict | None = None, inicial: dict | None = None, tormenta_desde_h: float | None = None
                 ) -> pd.DataFrame:
    """Escenario de la corrida en vivo (simulacion/en_vivo.py), con la misma física que la historia.

    modo «escenario»: tormenta de la situación elegida (a `tormenta_desde_h` del inicio; por defecto la de la
    situación). modo «real»: lluvia real de CEAZA-Met (`clima`, de simulacion/clima_vivo.leer). modo «catastrofe»:
    lluvia real del evento (simulacion/catastrofes.py). Sin `inicial` se simulan antes ANTECEDENTE_H horas para que
    el suelo llegue cargado como estaba; con `inicial` (seguir una corrida) se parte de ese estado."""
    rng = np.random.default_rng(semilla)
    t0 = pd.Timestamp(inicio)
    t0 = (t0.tz_localize("UTC") if t0.tzinfo is None else t0.tz_convert("UTC")).floor("min")
    previo = 0 if inicial is not None else ANTECEDENTE_H
    indice = pd.date_range(t0 - pd.Timedelta(hours=previo), periods=int((horas + previo) * 60), freq="min")
    tormentas, colocadas, info = [], [], {}
    if modo == "real":
        from simulacion import clima_vivo
        colocadas = clima_vivo.a_colocadas(clima["lluvia"]) if clima else []
        info = clima_vivo.resumen_publico(clima) if clima else {"error": "sin datos de CEAZA-Met"}
    elif modo == "catastrofe":
        from simulacion import catastrofes as K
        serie, usadas = K.lluvia_horaria(evento)
        colocadas = K.a_colocadas(serie)
        info = {"evento": evento, "estaciones": usadas, **K.resumen_lluvia(serie, evento)}
    else:
        sit = SITUACIONES[situacion]["tormenta"]
        if sit is not None:
            desde_h = sit[0] if tormenta_desde_h is None else tormenta_desde_h
            tormentas = [{"inicio": t0 + pd.Timedelta(hours=desde_h), "dur_h": sit[1], "pico_mm_h": sit[2]}]
    lluvias = lluvias_sitios(indice, tormentas, colocadas, rng)        # la lluvia real ya va en «lluvias»
    df = _construir(indice, tormentas, [], rng, terreno, inicial, lluvias=lluvias)
    if previo:                                   # se quita el precalentamiento del suelo
        n0 = previo * 60
        attrs = df.attrs
        df = df.iloc[n0:].reset_index(drop=True)
        df.attrs = attrs
        df.attrs["aluviones"] = {k: [{**x, "i_disparo": x["i_disparo"] - n0, "i_llegada": x["i_llegada"] - n0}
                                     for x in v if x["i_llegada"] >= n0] for k, v in attrs.get("aluviones", {}).items()}
    df.attrs.update(situacion=situacion, modo=modo, evento=evento, info=info)
    return df


def _construir(indice: pd.DatetimeIndex, tormentas: list, colocadas: list, rng: np.random.Generator,
               terreno: dict | None = None, inicial: dict | None = None,
               lluvias: dict[int, np.ndarray] | None = None) -> pd.DataFrame:
    """terreno: situación del terreno (simulacion/terreno.py); inicial: {nid: {"theta", "S"}} para seguir una corrida
    desde el minuto actual (si falta, el suelo parte en su valor típico)."""
    from simulacion import terreno as TE
    par = TE.parametros(terreno)
    df = pd.DataFrame({"ts": indice})
    df.attrs["estado_final"] = {}
    df["epoch"] = ((indice - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)).to_numpy()
    aluviones = {}
    for nid, p in PARAMS_SITIO.items():
        if lluvias is not None:
            ll = lluvias[nid]
        else:
            ll = H.serie_lluvia(indice, tormentas, rng, p["factor"], p["desfase"])
            ll = ll + H.serie_lluvia_historica(indice, colocadas, rng, p["factor"], p["desfase"])
        ini = (inicial or {}).get(nid, {})
        theta0 = par["theta"] if par["theta"] is not None else ini.get("theta", 12.0)
        fin = {}
        th, nv = H.simular_quebrada(indice, ll, rng, p["area"], p["base"] + par["base_cm"], p["k"], theta0=theta0,
                                    S0=ini.get("S", 0.0), escorrentia=par["escorrentia"], deshielo=par["deshielo"],
                                    amplifica=par["amplifica"], estado=fin)
        df.attrs["estado_final"][nid] = {"theta": fin["theta"], "S": fin["S"]}
        df[f"reservorio_n{nid:02d}"] = fin["serie_S"]          # para seguir la corrida desde cualquier minuto
        arriba = _aguas_arriba(nid)
        if arriba is None:
            ev = H.detectar_aluviones(indice, ll, th, umbral_mm_1h=par["umbral_mm_1h"])
            nv = nv + H.onda_aluvion(len(indice), ev)
        else:      # el aluvión se forma arriba y baja por el cauce con el retardo (km / C.VELOCIDAD_FLUJO_MS)
            ret = max(1, round((C.NODOS_BASE[nid]["km_cauce"] - C.NODOS_BASE[arriba]["km_cauce"]) * 1000 / C.VELOCIDAD_FLUJO_MS / 60))
            onda = np.clip(df[f"nivel_n{arriba:02d}"].to_numpy() - df[f"nivel_n{arriba:02d}"].min(), 0, None) * 0.7
            nv = nv + np.r_[np.zeros(ret), onda[:-ret]]
            ev = [{**x, "i_disparo": x["i_disparo"] + ret, "i_llegada": x["i_llegada"] + ret} for x in aluviones[arriba]
                  if x["i_llegada"] + ret < len(indice)]
        vib, infra = H.acustica(indice, nv, ll, ev, rng, p["base"])
        aluviones[nid] = ev
        df[f"lluvia_n{nid:02d}"] = ll
        df[f"humedad_n{nid:02d}"] = th
        df[f"nivel_n{nid:02d}"] = nv
        df[f"temp_n{nid:02d}"] = H.temperatura_aire(indice, ll)
        df[f"sol_n{nid:02d}"] = H.irradiancia(indice, ll)
        df[f"vib_n{nid:02d}"] = vib
        df[f"infra_n{nid:02d}"] = infra
    # los repetidores están en cerros: solo importa el sol (para su batería)
    for nid, cfg in C.NODOS_BASE.items():
        if cfg["rol"] != "sensor":
            df[f"sol_n{nid:02d}"] = H.irradiancia(indice, df["lluvia_n01"].to_numpy())
    df.attrs["tormentas"] = [{**s, "inicio": s["inicio"].isoformat()} for s in tormentas]
    df.attrs["historicas"] = [{"inicio": s["inicio"].isoformat(), "evento": s["evento"], "estacion": s["estacion"],
                               "total_mm": round(s["total_mm"], 1), "horas": len(s["mm_h"]),
                               "con_evento": s.get("con_evento", False), "km": s.get("km"),
                               "representatividad": s.get("representatividad", "desconocida")} for s in colocadas]
    df.attrs["aluviones"] = aluviones
    if colocadas:                         # ¿el simulador reproduce los eventos documentados? (central/historico.py)
        from central.historico import simulacion_vs_documentados
        df.attrs["vs_documentados"] = simulacion_vs_documentados(
            [{**c, "horas": len(c["mm_h"])} for c in colocadas], {k: v for k, v in aluviones.items() if k == min(aluviones)},
            indice[0])
    return df


def guardar(df: pd.DataFrame) -> dict:
    """Un CSV por nodo con el formato que lee HalSim:
    epoch,nivel_cm,lluvia_mm_h,humedad_pct,temp_c,sol,vib_um_s,infra_mpa."""
    DIR.mkdir(parents=True, exist_ok=True)
    rutas = {}
    for nid in C.NODOS_BASE:
        s = f"n{nid:02d}"
        sensor = nid in PARAMS_SITIO
        fuente = s if sensor else "n01"
        out = pd.DataFrame({"epoch": df["epoch"],
                            "nivel_cm": df[f"nivel_{fuente}"].round(2) if sensor else 0,
                            "lluvia_mm_h": df[f"lluvia_{fuente}"].round(3) if sensor else 0,
                            "humedad_pct": df[f"humedad_{fuente}"].round(2) if sensor else 0,
                            "temp_c": df[f"temp_{fuente}"].round(2),
                            "sol": df[f"sol_{s}"].round(3),
                            "vib_um_s": df[f"vib_{fuente}"].round(2) if sensor else -1,
                            "infra_mpa": df[f"infra_{fuente}"].round(1) if sensor else -1})
        rutas[nid] = DIR / f"escenario_{s}.csv"
        out.to_csv(rutas[nid], index=False)
    df.drop(columns=[c for c in df.columns if c.startswith(("temp_", "sol_"))]).to_csv(C.DATOS / "verdad_terreno.csv.gz", index=False)
    (DIR / "tormentas.json").write_text(json.dumps(df.attrs.get("tormentas", []), indent=1))
    # tormentas reales insertadas (el modelo reporta sus métricas aparte de las sintéticas)
    (DIR / "historicas.json").write_text(json.dumps(df.attrs.get("historicas", []), indent=1, ensure_ascii=False))
    (DIR / "vs_documentados.json").write_text(json.dumps(df.attrs.get("vs_documentados", {}), indent=1,
                                                          ensure_ascii=False, default=str))
    (DIR / "aluviones.json").write_text(json.dumps({f"N{k:02d}": v for k, v in df.attrs.get("aluviones", {}).items()}, indent=1))
    return rutas


if __name__ == "__main__":
    d = generar()
    print(guardar(d))
    print({k: len(v) for k, v in d.attrs["aluviones"].items()}, "aluviones por sensor")
