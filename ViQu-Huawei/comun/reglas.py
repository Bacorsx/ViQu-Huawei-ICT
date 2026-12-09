"""Reglas deterministas de alerta (semáforo Gris/Verde/Amarillo/Rojo).

Son reglas estáticas y auditables: cada alerta indica qué umbral se superó.
La misma función se usa en la capa crítica del gateway (en línea, por trama) y
en la capa Gold (recalculo histórico), para que ambas den el mismo resultado. Gris = sin dato confiable: un sensor con falla no se muestra como verde.
"""
from __future__ import annotations

import config as C

ORDEN = {"GRIS": -1, "VERDE": 0, "AMARILLO": 1, "ROJO": 2}


def evaluar(nivel_cm: float, subida_15min_cm: float, lluvia_1h_mm: float, trip_wire: bool = False,
            vib_nivel: int = 0, dato_dudoso: bool = False, prob_flujo: float | None = None,
            nota_regional: str = ""):
    """vib_nivel: 0 normal, 1 geófono sobre el umbral amarillo, 2 sobre el rojo (flags de la trama).
    prob_flujo: probabilidad del umbral regional (Mardones, 2019) con la lluvia del día y del día anterior; sobre su
    corte da amarillo aunque la lluvia horaria no llegue a su umbral (suelo cargado; config.LLUVIA_REGIONAL_AMARILLO).
    nota_regional: con qué isoterma se calculó (p. ej. «isoterma 3000 m (conservadora…)»), para el motivo."""
    motivos = {"ROJO": [], "AMARILLO": []}
    for estado, u in (("ROJO", C.ALERTA["rojo"]), ("AMARILLO", C.ALERTA["amarillo"])):
        if nivel_cm == nivel_cm and nivel_cm >= u["nivel_cm"]:
            motivos[estado].append(f"nivel {nivel_cm:.0f} cm ≥ {u['nivel_cm']}")
        if subida_15min_cm == subida_15min_cm and subida_15min_cm >= u["subida_15min_cm"]:
            ventana = "15 min" if C.VENTANA_SUBIDA_S == 900 else f"{C.VENTANA_SUBIDA_S:.0f} s"   # 30 s en la maqueta
            motivos[estado].append(f"subida {subida_15min_cm:.0f} cm/{ventana} ≥ {u['subida_15min_cm']}")
        if lluvia_1h_mm == lluvia_1h_mm and lluvia_1h_mm >= u["lluvia_1h_mm"]:
            motivos[estado].append(f"lluvia {lluvia_1h_mm:.1f} mm/1 h ≥ {u['lluvia_1h_mm']}")
    if trip_wire:
        motivos["ROJO"].append("cable de ruptura activado (posible flujo de detritos)")
    if (C.LLUVIA_REGIONAL_AMARILLO and prob_flujo is not None and prob_flujo == prob_flujo
            and prob_flujo >= C.UMBRAL_REGIONAL["corte"]):
        motivos["AMARILLO"].append(f"lluvia del día y del anterior sobre el umbral regional (P = {prob_flujo:.2f}, "
                                   "Mardones 2019" + (f"; {nota_regional}" if nota_regional else "") + ")")

    # Geófono: por sí solo nunca da rojo (un sismo o un camión también lo mueven). Da amarillo y, en el Kalman,
    # respalda un salto brusco de nivel (comun/kalman.hay_respaldo): el rojo lo pone el nivel o el cable de ruptura.
    if vib_nivel >= 2:
        motivos["AMARILLO"].append(f"vibración del suelo ≥ {C.VIBRACION['rojo']['vib_um_s']} µm/s "
                                   "(posible flujo de detritos, sismo o tránsito: confirmar con el nivel)")
    elif vib_nivel == 1:
        motivos["AMARILLO"].append(f"vibración del suelo ≥ {C.VIBRACION['amarillo']['vib_um_s']} µm/s sobre lo normal")
    if motivos["ROJO"]:
        return "ROJO", motivos["ROJO"]
    if motivos["AMARILLO"]:
        return "AMARILLO", motivos["AMARILLO"]
    if dato_dudoso:
        return "GRIS", ["sin medición de nivel confiable"]
    return "VERDE", []


BAJADAS_PARA_CONFIRMAR = 3   # lecturas seguidas bajo el umbral antes de bajar de nivel (histéresis)


def con_histeresis(previo: str, nuevo: str, bajadas: int) -> tuple[str, int]:
    """Sube de nivel de inmediato; baja solo tras varias lecturas seguidas más bajas.

    Evita que el semáforo parpadee cuando el nivel oscila justo en el umbral. Perder el sensor no baja una alerta:
    el gris solo aparece desde verde. Devuelve (estado vigente, contador de bajadas)."""
    if nuevo == "GRIS" and ORDEN[previo] > ORDEN["VERDE"]:
        return previo, bajadas
    if ORDEN[nuevo] >= ORDEN[previo]:
        return nuevo, 0
    bajadas += 1
    return (nuevo, 0) if bajadas >= BAJADAS_PARA_CONFIRMAR else (previo, bajadas)
