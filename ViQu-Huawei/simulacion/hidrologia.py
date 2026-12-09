"""Generador sintético de condiciones hidrometeorológicas para una quebrada árida.

No es un modelo hidrológico calibrado: es un generador plausible que produce
series con la forma esperada (lluvia frontal con ráfagas convectivas, humedad del
suelo que se carga, respuesta rápida del nivel y recesión), para probar la cadena
completa antes de tener datos de terreno. Paso de tiempo: 60 s.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

PASO_S = 60


def generar_tormentas(inicio: pd.Timestamp, dias: int, rng: np.random.Generator, n_tormentas: int | None = None):
    """Devuelve una lista de tormentas (inicio, duración_h, intensidad_pico_mm_h)."""
    if n_tormentas is None:
        n_tormentas = max(3, rng.poisson(dias / 18))
    t_max = dias * 24 - 36
    inicios = np.sort(rng.uniform(12, t_max, n_tormentas))
    # evita solapamiento fuerte entre tormentas
    for i in range(1, len(inicios)):
        inicios[i] = max(inicios[i], inicios[i - 1] + 40)
    tormentas = []
    for h in inicios:
        if h > t_max:
            break
        dur = float(rng.uniform(5, 22))
        pico = float(rng.choice([rng.uniform(1, 3), rng.uniform(3, 8), rng.uniform(8, 18)], p=[0.4, 0.4, 0.2]))
        tormentas.append({"inicio": inicio + pd.Timedelta(hours=float(h)), "dur_h": dur, "pico_mm_h": pico})
    return tormentas


def serie_lluvia(indice: pd.DatetimeIndex, tormentas, rng, factor_espacial=1.0, desfase_min=0):
    """Intensidad de lluvia en mm/h para cada minuto del índice."""
    t = (indice - indice[0]).total_seconds().to_numpy() / 3600.0
    lluvia = np.zeros(len(indice))
    for s in tormentas:
        t0 = (s["inicio"] - indice[0]).total_seconds() / 3600.0 + desfase_min / 60
        x = (t - t0) / s["dur_h"]
        m = (x > 0) & (x < 1)
        envolvente = np.zeros_like(t)
        envolvente[m] = np.sin(np.pi * x[m]) ** 1.5           # forma frontal
        # ráfagas convectivas (celdas pequeñas, cf. Cabré et al., 2023)
        rafagas = np.zeros_like(t)
        for _ in range(rng.integers(1, 4)):
            tc = t0 + rng.uniform(0.2, 0.8) * s["dur_h"]
            rafagas += rng.uniform(0.5, 1.6) * np.exp(-0.5 * ((t - tc) / rng.uniform(0.2, 0.7)) ** 2)
        lluvia += s["pico_mm_h"] * factor_espacial * envolvente * (0.55 + 0.45 * rafagas) * m
    ruido = rng.lognormal(0, 0.35, len(t))
    return np.clip(lluvia * ruido, 0, None)


def serie_lluvia_historica(indice: pd.DatetimeIndex, colocadas: list[dict], rng, factor_espacial=1.0, desfase_min=0):
    """Intensidad (mm/h por minuto) de hietogramas REALES (herramientas/historial_lluvia.py) puestos en el índice.

    colocadas: [{"inicio": Timestamp, "mm_h": array horario}]. Cada hora se reparte en sus 60 minutos con la misma
    variabilidad minuto a minuto que la lluvia sintética (lognormal, σ = 0,35), conservando el total de la hora."""
    lluvia = np.zeros(len(indice))
    for s in colocadas:
        i0 = int((s["inicio"] - indice[0]).total_seconds() // 60) + int(desfase_min)
        for h, mm in enumerate(s["mm_h"]):
            if mm <= 0:
                continue
            a, b = i0 + 60 * h, i0 + 60 * (h + 1)
            if a < 0 or b > len(indice):
                continue
            w = rng.lognormal(0, 0.35, 60)
            lluvia[a:b] += mm * factor_espacial * 60 * w / w.sum()     # mm/h en cada minuto; suma = mm de la hora
    return lluvia


def simular_quebrada(indice: pd.DatetimeIndex, lluvia_mm_h: np.ndarray, rng, area_factor=1.0,
                     nivel_base_cm=3.0, k_recesion_h=2.5, theta0=12.0, S0=0.0, escorrentia=1.0, deshielo=0.0,
                     amplifica=1.0, estado: dict | None = None):
    """Humedad de suelo (%) y nivel de agua (cm) a partir de la lluvia.

    theta0 y S0: estado inicial del suelo y del reservorio (para seguir una corrida en vivo desde el minuto actual).
    escorrentia, deshielo (mm/h mientras llueve) y amplifica: situación del terreno (simulacion/terreno.py).
    Si se pasa `estado` (dict), al terminar deja en él theta y S finales."""
    n = len(indice)
    dt_h = PASO_S / 3600.0
    theta = np.empty(n); nivel = np.empty(n); serie_S = np.empty(n)
    th, S = theta0, S0
    for i in range(n):
        p = lluvia_mm_h[i] * dt_h                                   # mm en el paso
        th += 0.9 * p - 0.0006 * (th - 11.0) * (PASO_S / 60)        # carga y secado (~28 h)
        th = min(th, 44.0)
        C = np.clip((th - 16.0) / 26.0, 0.03, 0.85)                 # coef. escorrentía variable
        aporte = C * p * escorrentia + (deshielo * dt_h if lluvia_mm_h[i] > 0.2 else 0.0)
        S += aporte * area_factor - S / k_recesion_h * dt_h          # reservorio lineal
        S = max(S, 0.0)
        theta[i] = th
        serie_S[i] = S
        nivel[i] = nivel_base_cm + 9.0 * amplifica * S ** 0.75
    if estado is not None:
        estado.update(theta=float(th), S=float(S), serie_S=serie_S)
    # pequeña oscilación diaria del caudal base
    horas = indice.hour.to_numpy() + indice.minute.to_numpy() / 60
    nivel += 0.6 * np.sin(2 * np.pi * (horas - 15) / 24)
    return theta, np.clip(nivel, 0, None)


def temperatura_aire(indice: pd.DatetimeIndex, lluvia_mm_h: np.ndarray):
    horas = indice.hour.to_numpy() + indice.minute.to_numpy() / 60
    t = 12 + 6 * np.sin(2 * np.pi * (horas - 9) / 24)
    return t - np.clip(lluvia_mm_h, 0, 6) * 0.6


def irradiancia(indice: pd.DatetimeIndex, lluvia_mm_h: np.ndarray):
    """Fracción de carga solar 0–1 (día despejado = 1)."""
    horas = indice.hour.to_numpy() + indice.minute.to_numpy() / 60
    sol = np.clip(np.sin(np.pi * (horas - 7.5) / 10.5), 0, None)
    nubes = np.where(pd.Series(lluvia_mm_h).rolling(180, min_periods=1).max().to_numpy() > 0.2, 0.25, 1.0)
    return sol * nubes


# ---------------------------------------------------------------------------
# Flujos de detritos (aluviones) y sus precursores acústicos
# ---------------------------------------------------------------------------
def detectar_aluviones(indice: pd.DatetimeIndex, lluvia_mm_h: np.ndarray, humedad: np.ndarray,
                       umbral_mm_1h: float = 9.0, humedad_min: float = 28.0, retardo_min: int = 35) -> list[dict]:
    """Instantes de llegada de un flujo de detritos al sitio del sensor.

    Criterio de disparo tipo umbral intensidad–duración: lluvia acumulada en 60 min
    sobre `umbral_mm_1h` con el suelo ya cargado. El flujo se forma en la parte alta
    de la cuenca y llega al sensor `retardo_min` después (un evento por tormenta)."""
    ll1h = pd.Series(lluvia_mm_h / 60).rolling(60, min_periods=1).sum().to_numpy()
    eventos, ultimo = [], -10 ** 9
    for i in np.flatnonzero((ll1h >= umbral_mm_1h) & (humedad >= humedad_min)):
        if i - ultimo < 24 * 60:
            continue
        ultimo = i
        llegada = i + retardo_min
        if llegada < len(indice):
            eventos.append({"i_disparo": int(i), "i_llegada": int(llegada), "llegada": indice[llegada].isoformat(),
                            "altura_cm": float(70 + 8 * min(ll1h[i] - umbral_mm_1h, 10))})
    return eventos


def onda_aluvion(n: int, eventos: list[dict]) -> np.ndarray:
    """Altura adicional (cm) del frente del flujo: subida en ~4 min y recesión en ~40 min."""
    extra = np.zeros(n)
    t = np.arange(n)
    for e in eventos:
        dt = t - e["i_llegada"]
        subida = (dt >= -4) & (dt < 0)
        extra[subida] += e["altura_cm"] * (dt[subida] + 4) / 4
        bajada = dt >= 0
        extra[bajada] += e["altura_cm"] * np.exp(-dt[bajada] / 40.0)
    return extra


def acustica(indice: pd.DatetimeIndex, nivel_cm: np.ndarray, lluvia_mm_h: np.ndarray, eventos: list[dict],
             rng: np.random.Generator, nivel_base_cm: float = 3.0) -> tuple[np.ndarray, np.ndarray]:
    """Vibración del suelo (µm/s RMS, geófono) e infrasonido (mPa RMS, 1–20 Hz) por minuto.

    Fuentes: fondo cultural y microsísmico (mayor de día), impacto de la lluvia, ruido del
    flujo turbulento (crece con el nivel), viento (solo infrasonido, sobre todo en la tarde)
    y el flujo de detritos, que se oye y se siente desde que se forma aguas arriba, decenas
    de minutos antes de llegar al sensor, y aumenta a medida que se acerca (cf. Arattano &
    Marchi, 2008; Badoux et al., 2009; Ingeniería UC, 2026). No es un modelo calibrado."""
    n = len(indice)
    horas = indice.hour.to_numpy() + indice.minute.to_numpy() / 60
    dia = np.clip(np.sin(np.pi * (horas - 7) / 14), 0, None)
    flujo = np.clip(nivel_cm - nivel_base_cm, 0, None)
    vib = (0.8 + 1.2 * dia) * rng.lognormal(0, 0.35, n) + 0.9 * lluvia_mm_h ** 0.7 + 0.03 * flujo ** 1.5
    viento = 15 + 90 * np.clip(np.sin(np.pi * (horas - 11) / 10), 0, None) ** 2
    infra = viento * rng.lognormal(0, 0.45, n) + 4 * lluvia_mm_h ** 0.8 + 0.25 * flujo ** 1.4
    for e in eventos:
        dv, di = firma_aluvion(n, e, rng)
        vib += dv
        infra += di
    return vib, infra


def firma_aluvion(n: int, e: dict, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Vibración e infrasonido que agrega un flujo de detritos (evento de detectar_aluviones
    o inyectado a mano desde la demostración)."""
    dt = np.arange(n) - e["i_llegada"]              # minutos respecto de la llegada al sensor
    escala = e["altura_cm"] / 90
    acerca = (dt >= -(e["i_llegada"] - e["i_disparo"])) & (dt < 0)
    perfil = np.zeros(n)
    perfil[acerca] = np.exp(dt[acerca] / 9.0)           # crece al acercarse (fuente más cercana)
    pasa = dt >= 0
    perfil[pasa] = np.exp(-dt[pasa] / 25.0)
    return (escala * 1500 * perfil * rng.lognormal(0, 0.25, n),
            escala * 4000 * perfil * rng.lognormal(0, 0.3, n))
