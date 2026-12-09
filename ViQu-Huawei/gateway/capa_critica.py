"""Capa crítica determinista del gateway (sub-segundo, sin Internet).

Procesa cada trama al llegar: filtro de Kalman en línea, subida en 15 min,
lluvia de la última hora y reglas del semáforo. No depende de la base de datos
ni de la capa analítica, por lo que sigue operando aunque estas fallen.

Coherencia antes del rojo (diagnóstico p. 26): un ROJO que solo se apoya en el nivel del propio sensor, sin respaldo
físico (geófono o cable), sin lluvia en la quebrada en la última hora y sin un vecino en amarillo o más, queda como
«ROJO sin confirmar»: se registra igual, pero con la indicación de verificar el sensor antes de escalar. Es el caso de
un nodo manipulado (clave extraída) o de un sensor dañado. Se confirma solo cuando aparece la evidencia.

Pérdida de señal (rama ViQu-Huawei, falencia B1): `vigilar(t)` revisa, aunque no lleguen tramas, qué sensores
callaron. Un sensor que calla con riesgo (alerta vigente, lluvia en la quebrada, umbral regional o pronóstico de rojo)
pasa a ROJO por pérdida de señal: es la firma del aluvión que arrastra el equipo. Sin riesgo, solo queda un aviso de
mantención. Si el repetidor también calló, el rojo queda sin confirmar (corte de radio, rayo o batería).

Umbral regional (Mardones, 2019) con la isoterma pronosticada que baja la central, o una conservadora sin ella
(comun/isoterma.IsotermaOperativa, config.ISOTERMA_OPERACION): la isoterma fija de 2.500 m era una brecha.

El simulador por lotes (simulacion/lote.py) usa esta misma clase, así que el gateway real y la simulación deciden igual.

Es un sistema de apoyo a la decisión: los cambios de estado quedan en el registro de alertas para el operador
autorizado (COGRID / SENAPRED), que decide la respuesta. El gateway no difunde avisos a la población.
"""
from __future__ import annotations

import json
import time
from collections import deque
from dataclasses import dataclass, field

import config as C
from comun.auditoria import RegistroFirmado
from comun.isoterma import IsotermaOperativa, prob_regional_operativa
from comun.kalman import KalmanNivel, hay_respaldo
from comun.reglas import ORDEN, evaluar, con_histeresis

ARCHIVO_ALERTAS = C.DATOS / "alertas_en_vivo.jsonl"
SEÑALES_DE_FLUJO = ("nivel", "subida", "cable", "vibración")   # la lluvia sola no confirma un aviso


def mide_flujo(estado: str, motivos: list[str]) -> bool:
    """El sensor ve el flujo por sí mismo con señal de rojo (no solo lluvia o viento, ni una subida menor de su tramo)."""
    return ORDEN.get(estado, 0) >= ORDEN["ROJO"] and any(m.startswith(SEÑALES_DE_FLUJO) for m in motivos)


@dataclass
class EstadoSensor:
    kf: KalmanNivel = field(default_factory=lambda: KalmanNivel(**C.KALMAN_FILTRO))
    niveles: deque = field(default_factory=lambda: deque(maxlen=60))
    lluvias: deque = field(default_factory=deque)       # (t, mm) de las últimas 24 h, para los umbrales por duración
    vistos: deque = field(default_factory=lambda: deque(maxlen=64))
    estado: str = "VERDE"
    bajadas: int = 0
    trip_t: float | None = None     # momento en que se cortó el cable de ruptura
    arranque: list = field(default_factory=list)   # primeras lecturas válidas, antes de iniciar el filtro
    t_amarillo: float | None = None # última vez que este sensor estuvo en amarillo o más
    lluvia_1h: float = 0.0          # lluvia de la última hora en su última lectura
    t_lluvia: float | None = None
    confirmado: bool = True         # el rojo vigente tiene evidencia que lo respalda
    t_ult: float | None = None      # hora de la última trama recibida (vigilancia de silencio)
    rapido: bool = False            # la última trama venía en modo rápido (se espera una por minuto)
    silencio: bool = False          # ya se informó la pérdida de señal en curso
    motivos: list = field(default_factory=list)    # motivos de la última evaluación
    prob_flujo: float | None = None # probabilidad del umbral regional con la lluvia propia (None: menos de 10 mm)
    prob_rango: list | None = None  # la misma con la banda de isotermas posibles [baja, alta]
    isoterma: dict | None = None    # isoterma con que se calculó (comun/isoterma.IsotermaOperativa.valor)
    ultimo: dict | None = None      # último resultado (nivel, subida...) para informar el silencio


class CapaCritica:
    def __init__(self, registrar=None, nodos: dict | None = None, pronosticador=None,
                 isoterma: IsotermaOperativa | None = None):
        self.sensores: dict[int, EstadoSensor] = {}
        self.registrar = registrar or registrar_alerta
        self.nodos = nodos if nodos is not None else C.NODOS
        self.t_repetidor: dict[int, float] = {}     # último latido de cada repetidor (testigo del enlace)
        # pronóstico en el borde (gateway/inferencia_borde.py): callable(capa, nid, t) -> dict | None. También puede
        # escribirse desde fuera en self.pronostico[nid] = {"t": ..., "rojo": bool, "horizonte_min": m}
        self.pronosticador = pronosticador
        self.pronostico: dict[int, dict] = {}
        # isoterma del umbral regional: pronóstico que baja la central (gateway/reenvio.py) o la conservadora
        self.isoterma = isoterma if isoterma is not None else IsotermaOperativa()

    def _evidencia(self, nid: int, t: float, lluvia_1h: float, subida: float = 0.0) -> bool:
        """¿Hay algo físico, además del nivel del propio sensor, que respalde un rojo? Según el tipo de fenómeno del
        sitio (config.SITIO_EVIDENCIAS, comun/sitio.py): lluvia en la quebrada (propia o del vecino, última hora), un
        vecino en amarillo o más en los últimos 30 min, o una subida al ritmo del rojo (crecidas sin lluvia: lago
        glaciar, lahar, deshielo)."""
        ev = C.SITIO_EVIDENCIAS
        if "subida" in ev and subida == subida and subida >= C.ALERTA["rojo"]["subida_15min_cm"]:
            return True
        if "lluvia" in ev and lluvia_1h >= LLUVIA_COHERENTE_MM:
            return True
        for v in _vecinos(self.nodos, nid):
            sv = self.sensores.get(v)
            if sv is None:
                continue
            if sv.t_amarillo is not None and t - sv.t_amarillo <= VENTANA_VECINO_S:
                return True
            if ("lluvia" in ev and sv.t_lluvia is not None and t - sv.t_lluvia <= 3600
                    and sv.lluvia_1h >= LLUVIA_COHERENTE_MM):
                return True
        return False

    def procesar(self, reg: dict) -> dict | None:
        """Recibe un registro decodificado; devuelve el resultado o None si es duplicado."""
        t0 = time.perf_counter()
        nid = reg["node_id"]
        cfg = self.nodos.get(nid, {})
        if cfg.get("rol") != "sensor":
            if cfg.get("rol") is not None or "repetidor" in reg.get("flags_txt", ""):
                self.t_repetidor[nid] = max(self.t_repetidor.get(nid, 0), reg["timestamp"])
            return None
        st = self.sensores.setdefault(nid, EstadoSensor())
        if reg["seq"] in st.vistos:                       # duplicado de la malla
            return None
        st.vistos.append(reg["seq"])
        t = reg["timestamp"]
        recuperada = None
        if st.silencio and st.t_ult is not None:
            recuperada = f"señal recuperada tras {round((t - st.t_ult) / 60)} min sin datos"
        st.t_ult = max(st.t_ult or t, t)
        st.silencio = False
        st.rapido = "modo_rapido" in reg.get("flags_txt", "")
        dist = reg["distancia_cm"]
        z = None if dist == 0xFFFF or "falla_sensor" in reg.get("flags_txt", "") else cfg["altura_sensor_cm"] - dist
        # Arranque: el filtro parte de la mediana de 3 lecturas válidas, para que un eco espurio
        # en la primera medición no lo inicie en un nivel falso (y dé una alerta roja falsa)
        if st.kf.x is None and len(st.arranque) < 3:
            if z is not None:
                st.arranque.append(z)
            if len(st.arranque) < 3:
                st.lluvias.append((t, reg["lluvia_mm"]))
                return {"node_id": nid, "timestamp": t, "estado": st.estado, "motivos": ["arranque del sensor: esperando 3 lecturas"],
                        "nivel_kf": round(sorted(st.arranque)[len(st.arranque) // 2], 1) if st.arranque else None,
                        "subida_15min": 0.0, "lluvia_1h": 0.0, "K": 0.0, "P": 0.0, "vib_nivel": reg.get("vib_nivel", 0),
                        "atipico": False,
                        "ms": round((time.perf_counter() - t0) * 1000, 3)}
            z = sorted(st.arranque)[1]
        st.lluvias.append((t, reg["lluvia_mm"]))
        if st.trip_t is None and "trip_wire" in reg.get("flags_txt", ""):
            st.trip_t = t
        trip_activo = st.trip_t is not None and t - st.trip_t < C.TRIP_ACTIVO_S   # luego, aviso de mantención
        while st.lluvias and t - st.lluvias[0][0] >= 48 * 3600:     # 48 h: día y día anterior (umbral regional)
            st.lluvias.popleft()
        lluvia_1h = sum(l for (tt, l) in st.lluvias if t - tt < 3600)
        lluvia_24h = sum(l for (tt, l) in st.lluvias if t - tt < 86400)
        lluvia_ant = sum(l for (tt, l) in st.lluvias if 86400 <= t - tt < 172800)
        st.isoterma = self.isoterma.valor(t)
        st.prob_flujo, st.prob_rango = prob_regional_operativa(lluvia_24h, lluvia_ant, st.isoterma)
        vib = reg.get("vib_nivel", 0) or 0
        # un salto brusco de nivel con vibración del suelo o cable recién cortado se acepta en esta misma lectura (frente de aluvión)
        respaldo = hay_respaldo(vib, trip_activo)
        kf = st.kf.paso(t, z, corroborado=respaldo)
        st.niveles.append((t, kf["nivel_kf"]))

        previos = [n for (tt, n) in st.niveles if t - tt >= C.VENTANA_SUBIDA_S]   # 15 min (30 s en la maqueta)
        subida = kf["nivel_kf"] - previos[-1] if previos else 0.0
        estado, motivos = evaluar(kf["nivel_kf"], subida, lluvia_1h, trip_activo, vib, dato_dudoso=z is None,
                                  prob_flujo=st.prob_flujo, nota_regional=st.isoterma["detalle"])
        if recuperada:
            motivos = motivos + [recuperada]
        if kf["salto"]:
            motivos = motivos + ["salto brusco de nivel aceptado " + ("con vibración del suelo o cable de ruptura" if respaldo else "al mantenerse en 3 lecturas")]
        elif kf["atipico"]:
            motivos = motivos + [f"lectura de {z:.0f} cm sin respaldo: se confirma con la próxima (posible eco)"]
        estado, st.bajadas = con_histeresis(st.estado, estado, st.bajadas)
        st.lluvia_1h, st.t_lluvia = lluvia_1h, t
        confirmado = True
        if estado == "ROJO":
            confirmado = respaldo or self._evidencia(nid, t, lluvia_1h, subida)
            if not confirmado:
                motivos = motivos + ["ROJO sin confirmar: sin " + ("lluvia, " if "lluvia" in C.SITIO_EVIDENCIAS else "subida brusca, ")
                                     + "vibración, cable ni vecino coherente en la quebrada "
                                     "(posible sensor dañado o manipulado)"]
        if ORDEN.get(estado, 0) >= ORDEN["AMARILLO"]:
            st.t_amarillo = t
        if st.trip_t is not None and not trip_activo:
            motivos = motivos + ["mantención: reponer cable de ruptura"]
        if kf["P"] > C.KALMAN["p_alerta"]:
            motivos = motivos + [f"incertidumbre alta del filtro (P={kf['P']:.1f})"]

        res = {"node_id": nid, "timestamp": t, "estado": estado, "motivos": motivos,
               "nivel_kf": round(kf["nivel_kf"], 1), "nivel_crudo": None if z is None else round(z, 1), "subida_15min": round(subida, 1),
               "lluvia_1h": round(lluvia_1h, 1),
               "K": round(kf["K"], 3), "P": round(kf["P"], 2),
               "vib_nivel": vib,
               "atipico": kf["atipico"], "salto": kf["salto"], "respaldo": respaldo, "confirmado": confirmado,
               "prob_flujo_regional": None if st.prob_flujo is None else round(st.prob_flujo, 3),
               "prob_flujo_rango": st.prob_rango, "isoterma_m": st.isoterma["cota_m"],
               "isoterma_origen": st.isoterma["origen"],
               "ms": None, "kalman": st.kf.ultimo}
        st.motivos, st.ultimo = motivos, res
        if self.pronosticador is not None:
            try:
                p = self.pronosticador(self, nid, t)
            except Exception as e:                                    # noqa: BLE001 — el pronóstico nunca frena la alerta
                p = {"error": str(e)}
            if p:
                res["pronostico"] = p
                if "rojo" in p:
                    self.pronostico[nid] = {"t": t, **p}
        if estado != st.estado:
            res["cambio"] = f"{st.estado}→{estado}" + ("" if confirmado else " (sin confirmar)")
            st.estado, st.confirmado = estado, confirmado
            self.registrar(res)
        elif estado == "ROJO" and confirmado and not st.confirmado:      # llegó la evidencia del rojo vigente
            res["cambio"] = "ROJO sin confirmar→ROJO confirmado"
            st.confirmado = True
            self.registrar(res)
        res["ms"] = round((time.perf_counter() - t0) * 1000, 3)
        return res


    # ------------------------------------------------------------------------------------------ pérdida de señal
    def _riesgo_silencio(self, nid: int, st: EstadoSensor, t: float) -> tuple[list[str], bool]:
        """Motivos de riesgo vigentes cuando el sensor calló, y si alguno es una señal de flujo (no solo lluvia)."""
        ventana = C.SILENCIO["ventana_riesgo_s"]
        motivos, flujo = [], False
        if ORDEN.get(st.estado, 0) >= ORDEN["AMARILLO"]:
            motivos.append(f"su último estado era {st.estado}")
            flujo = flujo or any(m.startswith(SEÑALES_DE_FLUJO) for m in st.motivos)
        if st.t_lluvia is not None and t - st.t_lluvia <= ventana and st.lluvia_1h >= LLUVIA_COHERENTE_MM:
            motivos.append(f"llovía {st.lluvia_1h:.1f} mm/h")
        if st.prob_flujo is not None and st.prob_flujo >= C.UMBRAL_REGIONAL["corte"]:
            motivos.append(f"lluvia sobre el umbral regional (P = {st.prob_flujo:.2f}, {st.isoterma['detalle']})")
        for v in _vecinos(self.nodos, nid):
            sv = self.sensores.get(v)
            if sv is None:
                continue
            if sv.t_amarillo is not None and t - sv.t_amarillo <= VENTANA_VECINO_S:
                motivos.append(f"el sensor N{v:02d} de la misma quebrada estuvo en {sv.estado}")
                # el vecino confirma solo si vio el flujo (nivel, subida, cable o vibración), no si fue solo por lluvia
                flujo = flujo or any(m.startswith(SEÑALES_DE_FLUJO) for m in sv.motivos)
            elif sv.t_lluvia is not None and t - sv.t_lluvia <= ventana and sv.lluvia_1h >= LLUVIA_COHERENTE_MM:
                motivos.append(f"llovía en N{v:02d} ({sv.lluvia_1h:.1f} mm/h)")
        p = self.pronostico.get(nid)
        if p and p.get("rojo") and t - p.get("t", -1e18) <= ventana:
            motivos.append(f"el modelo pronosticaba rojo a {p.get('horizonte_min', '?')} min")
            flujo = True
        return motivos, flujo

    def _repetidores_callados(self, t: float) -> bool:
        """True si hay repetidores conocidos y todos callaron: el silencio puede ser de la red, no del sensor."""
        if not self.t_repetidor:
            return False
        limite = C.SILENCIO["ciclos"] * C.INTERVALO_NORMAL_S
        return all(t - tt > limite for tt in self.t_repetidor.values())

    def vigilar(self, t: float) -> list[dict]:
        """Revisa los sensores que dejaron de transmitir (llamar cada pocos segundos, lleguen o no tramas).
        Devuelve los avisos que registró. Un mismo silencio se informa una sola vez."""
        avisos = []
        for nid, st in self.sensores.items():
            if st.t_ult is None or st.silencio:
                continue
            intervalo = (C.INTERVALO_RAPIDO_S if (st.rapido or ORDEN.get(st.estado, 0) >= ORDEN["AMARILLO"])
                         else C.INTERVALO_NORMAL_S)
            callado = t - st.t_ult
            if callado <= max(C.SILENCIO["ciclos"] * intervalo, C.SILENCIO["min_s"]):
                continue
            st.silencio = True
            minutos = round(callado / 60)
            riesgo, flujo = self._riesgo_silencio(nid, st, t)
            red_caida = self._repetidores_callados(t)
            u = st.ultimo or {}
            base = {"node_id": nid, "timestamp": t, "nivel_kf": u.get("nivel_kf"), "nivel_crudo": None,
                    "subida_15min": u.get("subida_15min", 0.0), "lluvia_1h": u.get("lluvia_1h", 0.0), "K": None,
                    "P": None, "vib_nivel": u.get("vib_nivel", 0), "atipico": False, "salto": False, "respaldo": False,
                    "sin_senal": True, "silencio_s": round(callado), "ms": 0.0}
            if riesgo:
                confirmado = flujo and not red_caida
                motivos = [f"pérdida de señal hace {minutos} min con riesgo: " + "; ".join(riesgo)
                           + " (posible arrastre del sensor por un aluvión)"]
                if red_caida:
                    motivos.append("el repetidor también dejó de transmitir: posible corte de radio, rayo o batería")
                if not confirmado:
                    motivos.append("ROJO sin confirmar: verificar en terreno o por cámara antes de escalar")
                res = {**base, "estado": "ROJO", "motivos": motivos, "confirmado": confirmado}
                if st.estado != "ROJO" or st.confirmado != confirmado:
                    res["cambio"] = f"{st.estado}→ROJO (pérdida de señal)" + ("" if confirmado else " (sin confirmar)")
                st.estado, st.confirmado, st.bajadas = "ROJO", confirmado, 0
                st.t_amarillo = t
            else:
                res = {**base, "estado": st.estado, "confirmado": st.confirmado, "aviso": "mantencion",
                       "motivos": [f"sin señal hace {minutos} min y sin riesgo en la quebrada: verificar el equipo "
                                   "(batería, robo o falla)"]}
            self.registrar(res)       # st.motivos conserva los de la última trama (lo que el sensor alcanzó a ver)
            avisos.append(res)
        return avisos


VENTANA_VECINO_S = 1800        # un vecino en amarillo o más en los últimos 30 min respalda el rojo
LLUVIA_COHERENTE_MM = C.ALERTA["amarillo"]["lluvia_1h_mm"]


def _vecinos(nodos: dict, nid: int) -> list[int]:
    q = nodos.get(nid, {}).get("quebrada")
    return [k for k, v in nodos.items() if k != nid and v.get("rol") == "sensor" and q and v.get("quebrada") == q]




def mensaje_operador(res: dict, quebrada: str | None) -> str:
    """Texto corto del cambio de estado para el operador autorizado (registro del gateway y panel). Es una pre-alerta
    técnica: la decisión de alertar o evacuar es del COGRID / SENAPRED (config.ENCUADRE, Ley 21.364)."""
    if res.get("sin_senal"):
        rojo = res["estado"] == "ROJO"
        etiqueta = res["estado"] + ("" if res.get("confirmado", True) or not rojo else " sin confirmar")
        texto = f"[{etiqueta} · SIN SEÑAL] {quebrada or 'N%02d' % res['node_id']}: {res['motivos'][0]}"
        accion = (C.ENCUADRE["accion_rojo"] if rojo and res.get("confirmado") else
                  C.ENCUADRE["accion_sin_confirmar"] if rojo else "verificar el equipo en la próxima visita")
        return f"{texto} → {accion}"
    texto = f"[{res['estado']}] {quebrada or 'N%02d' % res['node_id']}: nivel {res['nivel_kf']} cm, subida {res['subida_15min']} cm/15 min"
    if res.get("vib_nivel"):
        texto += ", vibración del suelo " + ("fuerte" if res["vib_nivel"] >= 2 else "sobre lo normal")
    accion = {"ROJO": C.ENCUADRE["accion_rojo"], "AMARILLO": C.ENCUADRE["accion_amarillo"]}.get(res["estado"])
    if res["estado"] == "ROJO" and res.get("confirmado") is False:
        texto = texto.replace("[ROJO]", "[ROJO sin confirmar]", 1)
        accion = C.ENCUADRE["accion_sin_confirmar"]
    return texto + (f" → {accion}" if accion else "")


_REGISTROS: dict = {}


def registro_alertas(ruta=None) -> RegistroFirmado:
    """Registro de alertas encadenado con HMAC (uno por archivo, compartido por los hilos del gateway)."""
    ruta = ruta or ARCHIVO_ALERTAS
    if ruta not in _REGISTROS or not ruta.exists():
        _REGISTROS[ruta] = RegistroFirmado(ruta)
    return _REGISTROS[ruta]


def registrar_alerta(res: dict, extra: dict | None = None) -> dict:
    """Deja el cambio de estado en el registro firmado de alertas del gateway, para el operador autorizado.
    No se difunde a la población (apoyo a la decisión)."""
    texto = mensaje_operador(res, C.NODOS.get(res["node_id"], {}).get("quebrada"))
    return registro_alertas().agregar({**res, **(extra or {}), "mensaje": texto,
                                       "destinatario": "operador autorizado (COGRID / SENAPRED)"})
