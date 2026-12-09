"""Situación del terreno en la simulación: suelo, isoterma, cauce y equipos. Se elige al iniciar y se puede cambiar en
plena corrida (capa 1): el escenario se recalcula desde el minuto actual, con el estado del suelo y del cauce de ese
momento (simulacion/en_vivo.py).

Son modificadores simples y explicables del modelo hidrológico (simulacion/hidrologia.py), no un modelo físico
completo. Cada opción dice qué cambia y por qué.
"""
from __future__ import annotations

# clave → (nombre, texto para el usuario, parámetros)
SUELO = {
    "normal": ("Según la lluvia", "El suelo se carga y se seca solo con la lluvia del escenario.", {"theta": None}),
    "seco": ("Seco", "Meses sin llover: el suelo absorbe casi todo y escurre poco.", {"theta": 10.0}),
    "humedo": ("Húmedo", "Llovió hace pocos días: parte de la lluvia ya escurre.", {"theta": 24.0}),
    "saturado": ("Saturado", "Varios días de lluvia: casi todo escurre; con la misma lluvia el aluvión se forma antes.",
                 {"theta": 36.0}),
}
ISOTERMA = {
    "normal": ("Normal (≈ 2.500 m)", "Llueve en la parte baja y media de la cuenca.", {"escorrentia": 1.0, "deshielo": 0.0}),
    "baja": ("Baja (< 2.000 m)", "En la cabecera nieva: parte de la precipitación queda como nieve y no escurre.",
             {"escorrentia": 0.55, "deshielo": 0.0}),
    "alta": ("Alta (> 3.500 m)", "Llueve sobre nieve en la cabecera: escurre más y se suma deshielo. Es la condición "
             "de los aluviones de 2015 y 2017.", {"escorrentia": 1.25, "deshielo": 0.8}),
}
# cota de la isoterma de cada opción, para el umbral regional del gateway simulado (comun/isoterma.IsotermaOperativa)
COTA_ISOTERMA_M = {"normal": 2500.0, "baja": 1800.0, "alta": 3600.0}

CAUCE = {
    "limpio": ("Limpio", "El cauce escurre libre.", {"base_cm": 0.0, "umbral_mm_1h": 9.0, "amplifica": 1.0}),
    "obstruido": ("Obstruido por sedimento", "Material suelto y ramas en el lecho: el nivel base sube y hay más material "
                  "para un flujo de detritos (se dispara con menos lluvia).",
                  {"base_cm": 12.0, "umbral_mm_1h": 7.0, "amplifica": 1.2}),
}
# fallas de equipos que se pueden provocar (además de desconectar un equipo o cortar el enlace)
FALLAS = {
    "radar_n01": "Radar de N01 con falla (lecturas erráticas)",
    "radar_n03": "Radar de N03 con falla (lecturas erráticas)",
}
POR_DEFECTO = {"suelo": "normal", "isoterma": "normal", "cauce": "limpio", "fallas": []}


def normalizar(t: dict | None) -> dict:
    t = {**POR_DEFECTO, **(t or {})}
    t["suelo"] = t["suelo"] if t["suelo"] in SUELO else "normal"
    t["isoterma"] = t["isoterma"] if t["isoterma"] in ISOTERMA else "normal"
    t["cauce"] = t["cauce"] if t["cauce"] in CAUCE else "limpio"
    t["fallas"] = sorted(f for f in t.get("fallas") or [] if f in FALLAS)
    return t


def parametros(t: dict | None) -> dict:
    """Parámetros del modelo hidrológico para una situación del terreno."""
    t = normalizar(t)
    return {**SUELO[t["suelo"]][2], **ISOTERMA[t["isoterma"]][2], **CAUCE[t["cauce"]][2]}


def cota_isoterma(t: dict | None) -> float:
    """Isoterma del escenario [m]: el gateway simulado la usa como si fuera el pronóstico (recortada a 3.500 m)."""
    return COTA_ISOTERMA_M[normalizar(t)["isoterma"]]


def resumen(t: dict | None) -> str:
    t = normalizar(t)
    partes = [f"suelo {SUELO[t['suelo']][0].lower()}", f"isoterma {ISOTERMA[t['isoterma']][0].lower()}",
              f"cauce {CAUCE[t['cauce']][0].lower()}"]
    partes += [FALLAS[f] for f in t["fallas"]]
    return " · ".join(partes)


def radares_con_falla(t: dict | None) -> set[int]:
    return {int(f[-2:]) for f in normalizar(t)["fallas"] if f.startswith("radar_n")}
