"""Filtro de Kalman lineal de "caja blanca" para el nivel de agua (sección 6.1).

Estado x = [nivel (cm), velocidad (cm/min)], modelo de velocidad constante con
paso de tiempo variable (las lecturas llegan cada 5 min o cada 1 min en modo
rápido, y algunas se pierden en la red).

Se implementa con numpy para que cada término sea visible; es equivalente a
filterpy.kalman.KalmanFilter con F, Q y R recalculados en cada paso.
Se expone en cada lectura la ganancia K_k (componente de nivel) y la varianza
P_k|k, que el panel muestra tal como indica el informe.

Detección de valores atípicos: si la innovación supera `gate_sigma` desviaciones,
la lectura se trata como posible eco espurio. Pero el frente de un aluvión es justamente
un salto brusco, y retenerlo retrasa la alerta más importante. Por eso el salto se acepta:

  * de inmediato si una señal propia de un flujo de detritos lo respalda (`corroborado`: vibración del
    suelo sobre su umbral o corte reciente del cable de ruptura; ver `hay_respaldo`);
  * sin respaldo, cuando se repite `max_rechazos` + 1 veces seguidas hacia el mismo lado y en un nivel
    coherente (±`tolerancia_cm` o ±20 % del salto). Un eco cae a una distancia al azar; el agua no.
    Con el modo rápido del nodo (activado por el mismo salto) son 2 min.

Un eco aislado o una ráfaga de ecos (insecto, rama, gotas) se descarta y no mueve el semáforo.
Al aceptar un salto se abre la covarianza para que el filtro siga al nivel nuevo sin arrastre.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class KalmanNivel:
    q_nivel: float = 0.05
    q_vel: float = 0.02
    r_medicion: float = 4.0
    gate_sigma: float = 4.0
    max_rechazos: int = 2             # saltos seguidos coherentes que se descartan antes de aceptar el nivel nuevo
    tolerancia_cm: float = 15.0       # dos saltos son coherentes si caen a menos de esto (o del 20 % del salto)
    x: np.ndarray | None = None
    P: np.ndarray = field(default_factory=lambda: np.diag([100.0, 1.0]))
    t_ult: float | None = None
    rechazos_seguidos: int = 0
    signo_rechazo: float = 0.0        # sentido del último salto descartado
    z_rechazo: float = 0.0            # lectura del último salto descartado
    ultimo: dict | None = None        # detalle numérico del último paso (lo muestra el visor con las fórmulas)

    def paso(self, t: float, z: float | None, corroborado: bool = False) -> dict:
        """Procesa una lectura (z = None si no hay medición válida).

        corroborado: otra señal física respalda un cambio brusco; un salto se acepta sin esperar."""
        if self.x is None:
            if z is None:
                return {"nivel_kf": np.nan, "vel_kf": np.nan, "K": np.nan, "P": np.nan, "atipico": False, "salto": False,
                        "innovacion": np.nan}
            self.x, self.t_ult = np.array([z, 0.0]), t
            return {"nivel_kf": z, "vel_kf": 0.0, "K": 1.0, "P": self.P[0, 0], "atipico": False, "salto": False, "innovacion": 0.0}

        dt = max((t - self.t_ult) / 60.0, 1e-3)          # minutos
        self.t_ult = t
        F = np.array([[1.0, dt], [0.0, 1.0]])
        Q = np.array([[self.q_nivel * dt + self.q_vel * dt**3 / 3, self.q_vel * dt**2 / 2],
                      [self.q_vel * dt**2 / 2, self.q_vel * dt]])
        x_ant, P_ant = self.x.copy(), self.P.copy()
        self.x = F @ self.x                               # predicción
        self.P = F @ self.P @ F.T + Q
        if self.x[0] < 0:
            self.x[0] = 0.0
        x_pred, P_pred = self.x.copy(), self.P.copy()

        K = np.array([0.0, 0.0]); atipico = False; salto = False; y = np.nan; S = np.nan
        if z is not None:
            Hm = np.array([[1.0, 0.0]])
            y = z - self.x[0]                             # innovación
            S = self.P[0, 0] + self.r_medicion
            fuera = abs(y) > self.gate_sigma * np.sqrt(S)
            mismo_sentido = (self.rechazos_seguidos > 0 and np.sign(y) == self.signo_rechazo
                             and abs(z - self.z_rechazo) <= max(self.tolerancia_cm, 0.2 * abs(y)))
            confirmado = corroborado or (mismo_sentido and self.rechazos_seguidos >= self.max_rechazos)
            if fuera and not confirmado:
                atipico = True
                self.rechazos_seguidos = self.rechazos_seguidos + 1 if mismo_sentido else 1
                self.signo_rechazo, self.z_rechazo = float(np.sign(y)), float(z)
            else:
                if fuera:                                 # salto real: abre la covarianza y sigue al nivel nuevo
                    salto = True
                    self.P = self.P + np.diag([y * y, (y / dt) ** 2])
                    S = self.P[0, 0] + self.r_medicion
                self.rechazos_seguidos = 0
                self.signo_rechazo = 0.0
                K = (self.P @ Hm.T / S).ravel()
                self.x = self.x + K * y                   # actualización
                self.P = (np.eye(2) - np.outer(K, Hm)) @ self.P
        r = lambda a: np.round(np.asarray(a, float), 4).tolist()
        self.ultimo = {"dt_min": round(dt, 3), "x_ant": r(x_ant), "P_ant": r(P_ant), "F": r(F), "Q": r(Q), "x_pred": r(x_pred),
                       "P_pred": r(P_pred), "z": None if z is None else round(float(z), 2), "y": None if z is None else round(float(y), 3),
                       "S": None if z is None else round(float(S), 4), "R": self.r_medicion, "K": r(K), "x": r(self.x), "P": r(self.P),
                       "atipico": atipico, "salto": salto, "corroborado": bool(corroborado), "gate": round(float(self.gate_sigma * np.sqrt(S)), 3) if z is not None else None}
        return {"nivel_kf": float(max(self.x[0], 0.0)), "vel_kf": float(self.x[1]), "K": float(K[0]),
                "P": float(self.P[0, 0]), "atipico": atipico, "salto": salto,
                "innovacion": float(y) if z is not None else np.nan}


def hay_respaldo(vib_nivel: int = 0, trip_wire: bool = False) -> bool:
    """¿Una señal física independiente del ultrasonido respalda un cambio brusco de nivel?

    Cuentan el geófono sobre su umbral amarillo (flag de la trama) y el corte reciente del cable de ruptura (< 2 h; la
    bandera de la trama no sirve porque queda puesta hasta que se repone). Probado contra 180 días simulados, NO sirven:
      * la lluvia: las gotas son la principal fuente de ecos del ultrasonido;
      * el modo rápido: lo activa el propio salto."""
    return bool(trip_wire or (vib_nivel or 0) >= 1)
