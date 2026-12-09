"""Isoterma 0 °C estimada con la temperatura del aire a la cota de un punto (falencia C3 del análisis de madurez).

    I0 ≈ z + T / Γ        con Γ el gradiente vertical de temperatura (6,5 °C/km, atmósfera estándar)

La isoterma define cuánta cuenca recibe lluvia en vez de nieve: es uno de los tres predictores del umbral regional de
Mardones (2019) y la variable que la literatura chilena muestra decisiva en los aluviones (Garreaud, 2013; Wilcox et
al., 2016). El gradiente real en tormenta suele ser menor (aire saturado, ≈ 5–6 °C/km): calibrar contra el
radiosondeo de la DMC (Santo Domingo / Antofagasta) fuera de línea. Sin temperatura, se usa la isoterma de referencia.
"""
from __future__ import annotations

import time

import numpy as np

import config as C


def isoterma_m(temp_aire_c, cota_m, gradiente_c_por_km: float | None = None):
    """Altura estimada de la isoterma 0 °C [m s. n. m.]. Acepta números o arreglos; NaN → isoterma de referencia."""
    g = (gradiente_c_por_km or C.ISOTERMA["gradiente_c_por_km"]) / 1000.0
    t = np.asarray(temp_aire_c, dtype=float)
    z = np.asarray(cota_m, dtype=float)
    i0 = np.clip(z + t / g, C.ISOTERMA["min_m"], C.ISOTERMA["max_m"])
    i0 = np.where(np.isnan(i0), C.UMBRAL_REGIONAL["isoterma_ref_m"], i0)
    return float(i0) if i0.ndim == 0 else i0


class IsotermaOperativa:
    """Isoterma con que el gateway evalúa el umbral regional en operación (config.ISOTERMA_OPERACION).

    Orden: una isoterma fijada (simulación o maqueta: la del escenario) > el pronóstico que bajó la central, si cubre
    la hora de la lectura > la conservadora. El pronóstico llega por otro hilo (gateway/reenvio.py): se reemplaza de
    una vez, nunca se modifica en el lugar.
    """

    def __init__(self, fija_m: float | None = None, origen_fija: str = "escenario"):
        self._serie: tuple = ()               # ((t_unix, cota_m), ...) ordenada
        self.fuente: str | None = None
        self.recibido: float | None = None
        self.fija_m = None if fija_m is None else self._recortar(fija_m)
        self.origen_fija = origen_fija

    @staticmethod
    def _recortar(cota: float) -> float:
        return float(min(max(float(cota), C.ISOTERMA["min_m"]), C.ISOTERMA_OPERACION["max_valida_m"]))

    def fijar(self, cota_m: float | None, origen: str = "escenario") -> None:
        self.fija_m = None if cota_m is None else self._recortar(cota_m)
        self.origen_fija = origen

    def actualizar(self, dato: dict | None, ahora: float | None = None) -> bool:
        """Pronóstico que bajó la central: {"serie": [[t_unix, cota_m], ...], "fuente": str}. Lo que no es un par de
        números finitos se descarta; devuelve False si no quedó nada útil (y se conserva el pronóstico anterior)."""
        if not isinstance(dato, dict) or not isinstance(dato.get("serie"), list):
            return False
        pares = []
        for x in dato["serie"][:C.ISOTERMA_OPERACION["max_horas"]]:
            try:
                t, z = float(x[0]), float(x[1])
            except (TypeError, ValueError, IndexError, KeyError):
                continue
            if np.isfinite(t) and np.isfinite(z):
                pares.append((t, self._recortar(z)))
        if not pares:
            return False
        self._serie = tuple(sorted(pares))
        self.fuente = str(dato.get("fuente") or "pronóstico de la central")[:120]
        self.recibido = time.time() if ahora is None else ahora
        return True

    def valor(self, t: float) -> dict:
        """{"cota_m", "origen" (fija | pronostico | conservadora), "rango_m": (baja, alta), "detalle"}."""
        U = C.ISOTERMA_OPERACION
        if self.fija_m is not None:
            return {"cota_m": self.fija_m, "origen": "fija", "rango_m": (self.fija_m, self.fija_m),
                    "detalle": f"isoterma {self.fija_m:.0f} m ({self.origen_fija})"}
        serie = self._serie
        if serie and min(abs(tt - t) for tt, _ in serie) <= U["cobertura_s"]:
            dia = [z for tt, z in serie if abs(tt - t) <= U["ventana_s"]]
            cota = max(dia)
            return {"cota_m": cota, "origen": "pronostico", "rango_m": (min(dia), cota),
                    "detalle": f"isoterma {cota:.0f} m (pronóstico, modelo)"}
        cota = self._recortar(U["conservadora_m"])
        return {"cota_m": cota, "origen": "conservadora", "rango_m": tuple(U["banda_sin_pronostico_m"]),
                "detalle": f"isoterma {cota:.0f} m (conservadora: sin pronóstico vigente)"}

    def estado(self, t: float) -> dict:
        """Para la pantalla del gateway."""
        v = self.valor(t)
        return {**v, "rango_m": list(v["rango_m"]), "fuente": self.fuente if v["origen"] == "pronostico" else None,
                "recibido": self.recibido, "horas": len(self._serie)}


def prob_regional_operativa(lluvia_dia_mm: float, lluvia_ant_mm: float, iso: dict) -> tuple[float | None, list | None]:
    """Probabilidad del umbral regional con la isoterma operativa y su rango con la banda de isotermas posibles.
    (None, None) si la lluvia del día y del anterior no llega al mínimo: fuera de la calibración del umbral."""
    if not C.UMBRAL_REGIONAL_ACTIVO or lluvia_dia_mm + lluvia_ant_mm < C.ISOTERMA_OPERACION["lluvia_min_mm"]:
        return None, None                      # el sitio no tiene umbral regional, o la lluvia está fuera de calibración
    p = float(C.prob_flujo_regional(lluvia_dia_mm, lluvia_ant_mm, iso["cota_m"]))
    lo, hi = (float(C.prob_flujo_regional(lluvia_dia_mm, lluvia_ant_mm, z)) for z in iso["rango_m"])
    return p, [round(lo, 3), round(hi, 3)]
