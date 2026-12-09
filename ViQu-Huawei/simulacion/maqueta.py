"""Maqueta virtual: la física de la poza de medición y el guion de la demostración (docs/PROTOTIPO_Y_MAQUETA.md).

Sirve para tres cosas, sin hardware:
  1. **Calibrar** el perfil «maqueta» del modelo de borde (herramientas/calibrar_perfil.py): genera sesiones al azar
     (bomba, lluvia, aluviones) con la misma física de la maqueta real.
  2. **Probar el guion** de 5 minutos con la lógica real del gateway: capa crítica, pérdida de señal, modelo de borde
     con su perfil y la pantalla del gateway (estado_borde.json → /api/v1/borde → #/gateway).
  3. **Ensayar la demo** frente al jurado si la maqueta física falla.

Física (en unidades SI): la poza es un estanque con orificio de fondo (ley de Torricelli), igual que una alcantarilla
que se tapa: A·dh/dt = Q_entrada − Cd·a·√(2 g h), con rebalse a 25 cm. La entrada es la bomba (0–0,42 L/s, perilla
PWM) más el pulso del balde de 20 L (aluvión). El canal de 120 cm tarda unos segundos en llevar el agua a la poza. El
nodo N01 (cabecera) mide la lámina del canal; el N03 (salida) mide la poza con el radar a 45 cm.

    VIQU_PERFIL=maqueta python -m simulacion.maqueta vivo            # guion en tiempo real (pantalla #/gateway)
    VIQU_PERFIL=maqueta python -m simulacion.maqueta vivo --factor 4 # 4 veces más rápido
    python -m simulacion.maqueta guion                               # resumen del guion, sin tiempo real
"""
from __future__ import annotations

import argparse
import math
import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np

G = 9.81
DT_FISICA = 0.25          # s, paso de integración
INTERVALO_LECTURA_S = 5.0 # el nodo de la maqueta transmite cada 5 s en modo rápido (firmware sensor_maqueta)
RETARDO_CANAL_S = 3.0     # tránsito por el canal de 120 cm
TIP_MM = 0.2              # balancín del pluviómetro
N01, N03, N02 = 1, 3, 2


@dataclass
class Geometria:
    area_m2: float = 0.30 * 0.20
    orificio_mm: float = 23.0
    cd: float = 0.6
    rebalse_cm: float = 25.0
    caudal_bomba_max_l_s: float = 0.42
    altura_radar_cm: float = 45.0
    balde_l: float = 20.0
    balde_tau_s: float = 6.0          # vaciado del balde: Q(t) = V/τ · e^(−t/τ)

    @classmethod
    def desde_perfil(cls, perfil) -> "Geometria":
        g = getattr(perfil, "geometria", {}) or {}
        return cls(**{k: v for k, v in g.items() if k in cls.__dataclass_fields__})

    def equilibrio_cm(self, q_l_s: float) -> float:
        a = math.pi * (self.orificio_mm / 2000) ** 2
        return min(100 * (q_l_s / 1000 / (self.cd * a)) ** 2 / (2 * G), self.rebalse_cm)


@dataclass
class Tramo:
    nombre: str
    dur_s: float
    bomba: float                 # 0–1 de la perilla PWM
    lluvia_mm_min: float = 0.0   # sobre el pluviómetro (nebulizadores)
    balde: bool = False          # se abre el balde al inicio del tramo
    arrastre: bool = False       # se apaga N03 al inicio del tramo («el aluvión arrastra el sensor»)


# Guion de la demostración (§7 de docs/PROTOTIPO_Y_MAQUETA.md), con calentamiento para que el modelo tenga historia
# (normal → intermedio → la crecida sigue subiendo → aluvión → el aluvión arrastra el sensor). En «creciente» el nivel
# todavía está bajo el rojo: es donde el modelo debe anticipar el peligro antes de que las reglas lo vean.
GUION = [
    Tramo("normal", 120, 0.30),
    Tramo("llega la lluvia", 40, 0.35, 1.2),
    Tramo("intermedio", 50, 0.70, 1.2),
    Tramo("creciente", 60, 1.00, 1.2),
    Tramo("aluvion", 40, 1.00, 1.0, balde=True),
    Tramo("arrastre", 45, 1.00, 0.6, arrastre=True),
]


@dataclass
class Estado:
    t: float = 0.0
    h_poza_cm: float = 0.5
    h_canal_cm: float = 0.0
    lluvia_acum_mm: float = 0.0
    balde_t0: float | None = None
    trip: bool = False
    n03_apagado: bool = False
    historia_q: deque = field(default_factory=deque)     # (t, Q) para el retardo del canal


class MaquetaVirtual:
    """Integra la física paso a paso. Lecturas: diccionarios con lo que mediría cada nodo."""

    def __init__(self, geo: Geometria | None = None, ruido_cm: float = 0.15, semilla: int = 0):
        self.g = geo or Geometria()
        self.e = Estado()
        self.ruido = ruido_cm
        self.rng = np.random.default_rng(semilla)
        self.a_orif = math.pi * (self.g.orificio_mm / 2000) ** 2

    def caudal_entrada(self, tramo: Tramo) -> float:
        """L/s que entran al canal: bomba + balde (si está abierto)."""
        q = max(0.0, min(1.0, tramo.bomba)) * self.g.caudal_bomba_max_l_s
        if self.e.balde_t0 is not None:
            dt = self.e.t - self.e.balde_t0
            if dt >= 0:
                q += self.g.balde_l / self.g.balde_tau_s * math.exp(-dt / self.g.balde_tau_s)
        return q

    def paso(self, tramo: Tramo, dt: float = DT_FISICA) -> None:
        e = self.e
        q_in = self.caudal_entrada(tramo)
        e.historia_q.append((e.t, q_in))
        while e.historia_q and e.historia_q[0][0] < e.t - RETARDO_CANAL_S - 1:
            e.historia_q.popleft()
        q_poza = next((q for (tt, q) in e.historia_q if tt >= e.t - RETARDO_CANAL_S), q_in)
        # lámina del canal en la cabecera (relación tipo Manning, a ojo: con la bomba al máximo ≈ 1,3 cm y con el pulso
        # del balde ≈ 4 cm). Se expresa relativa a la bomba de cada maqueta, para que una maqueta chica mida igual.
        e.h_canal_cm = 2.2 * (q_in / self.g.caudal_bomba_max_l_s * 0.42) ** 0.6
        if e.balde_t0 is not None and 0 <= e.t - e.balde_t0 <= self.g.balde_tau_s:
            e.trip = True                                    # el frente del aluvión corta el cable de ruptura
        h = e.h_poza_cm / 100
        q_out = self.g.cd * self.a_orif * math.sqrt(2 * G * max(h, 0.0))
        h += (q_poza / 1000 - q_out) / self.g.area_m2 * dt
        e.h_poza_cm = min(max(h * 100, 0.0), self.g.rebalse_cm)
        e.lluvia_acum_mm += tramo.lluvia_mm_min / 60 * dt
        e.t += dt

    def vibracion(self, tramo: Tramo) -> int:
        q = self.caudal_entrada(tramo) / self.g.caudal_bomba_max_l_s     # relativo a la bomba de esta maqueta
        return 2 if q > 3.5 else 1 if q > 1.4 else 0

    def medir(self, h_cm: float) -> float:
        return max(0.0, h_cm + float(self.rng.normal(0, self.ruido)))


def recorrer(tramos: list[Tramo], maqueta: MaquetaVirtual | None = None, intervalo_s: float = INTERVALO_LECTURA_S):
    """Genera (t, tramo, lecturas) cada `intervalo_s`: lecturas = {nid: {"nivel_cm", "lluvia_mm", "vib", "trip"}}.
    N03 deja de aparecer cuando lo «arrastra» el aluvión. También devuelve el nivel verdadero de la poza."""
    m = maqueta or MaquetaVirtual()
    prox, lluvia_prev = 0.0, 0.0
    for tr in tramos:
        fin = m.e.t + tr.dur_s
        if tr.balde:
            m.e.balde_t0 = m.e.t
        if tr.arrastre:
            m.e.n03_apagado = True
        while m.e.t < fin - 1e-9:
            m.paso(tr)
            if m.e.t + 1e-9 >= prox:
                tips_total = math.floor(m.e.lluvia_acum_mm / TIP_MM + 1e-9) * TIP_MM
                lluvia = round(tips_total - lluvia_prev, 1)
                lluvia_prev = tips_total
                vib = m.vibracion(tr)
                lect = {N01: {"nivel_cm": m.medir(m.e.h_canal_cm), "lluvia_mm": lluvia, "vib": 0, "trip": m.e.trip}}
                if not m.e.n03_apagado:
                    lect[N03] = {"nivel_cm": m.medir(m.e.h_poza_cm), "lluvia_mm": lluvia, "vib": vib, "trip": False}
                yield m.e.t, tr, lect, m.e.h_poza_cm
                prox += intervalo_s


# ------------------------------------------------------------------------------------------------- sesiones al azar
def hidrograma(lluvia_mm_min: np.ndarray, base: float, ganancia: float, tau_s: float, paso_s: float = 5.0,
               ruido: np.ndarray | None = None) -> np.ndarray:
    """Perilla de la bomba (0–1) que sigue a la lluvia como un reservorio lineal: la crecida llega después de la
    lluvia, igual que en la quebrada. Es el protocolo de operación de la maqueta (el operador sube la bomba según la
    tabla del guion) y lo que hace que el modelo de la quebrada tenga sentido en la poza."""
    s, out = 0.0, np.empty(len(lluvia_mm_min))
    for i, l in enumerate(lluvia_mm_min):
        s += (l - s) * paso_s / tau_s
        out[i] = base + ganancia * s + (0.0 if ruido is None else ruido[i])
    return np.clip(out, 0.05, 1.0)


def sesion_azar(rng: np.random.Generator, minutos: float | None = None) -> list[Tramo]:
    """Una sesión de práctica de la maqueta en tramos de 5 s: 0–3 tormentas al azar, la bomba siguiendo a la lluvia
    (hidrograma) y, a veces, un aluvión (balde) cuando el caudal ya está alto. Empieza en calma (historia del modelo)."""
    base = float(rng.uniform(0.1, 0.35))
    paso = INTERVALO_LECTURA_S
    n = int(float(minutos or rng.uniform(7, 12)) * 60 / paso)
    lluvia = np.zeros(n)
    for _ in range(int(rng.integers(0, 4))):
        ini, dur = int(rng.integers(10, max(11, n - 12))), int(rng.integers(6, 30))
        lluvia[ini:ini + dur] += rng.uniform(0.3, 1.6)
    bomba = hidrograma(lluvia, base, float(rng.uniform(0.4, 0.75)), float(rng.uniform(30, 80)), paso,
                       rng.normal(0, 0.02, n))
    altos = np.where(bomba > 0.7)[0]
    i_balde = int(rng.choice(altos)) if len(altos) and rng.random() < 0.3 else -1
    tramos = [Tramo("calma", float(rng.uniform(130, 180)), base)]
    tramos += [Tramo("azar", paso, float(bomba[i]), float(lluvia[i]), balde=i == i_balde) for i in range(n)]
    return tramos


def a_registros(lecturas: dict, t: float, seq: dict, altura_cm: dict, t0: float = 1.8e9) -> list[dict]:
    """Lecturas de la maqueta → registros como los entrega gateway/ingesta.py (para la capa crítica)."""
    regs = []
    for nid, l in lecturas.items():
        seq[nid] = seq.get(nid, 0) + 1
        flags = ["modo_rapido"] + (["trip_wire"] if l.get("trip") else [])
        regs.append({"node_id": nid, "seq": seq[nid], "timestamp": t0 + t,
                     "distancia_cm": int(round(altura_cm.get(nid, 45) - l["nivel_cm"])) if l["nivel_cm"] is not None else 0xFFFF,
                     "lluvia_mm": l["lluvia_mm"], "vib_nivel": l["vib"], "flags_txt": ",".join(flags),
                     "bateria_mv": 3900, "humedad_pct": 20.0})
    return regs


# ------------------------------------------------------------------------------------------------- en vivo
def vivo(factor: float = 1.0, tramos: list[Tramo] | None = None, publicar_cada_s: float = 1.0, eco=print) -> dict:
    """Corre el guion con la lógica real del gateway (capa crítica + modelo de borde con el perfil activo) y publica
    la pantalla del gateway (estado_borde.json) y el semáforo local. Exige VIQU_PERFIL=maqueta…"""
    import config as C
    from comun import perfiles as PF
    from gateway import estado_borde
    from gateway.capa_critica import CapaCritica, registrar_alerta
    from gateway.inferencia_borde import cargar_pronosticador
    from gateway.semaforo_local import Semaforo, peor_estado

    if not C.PERFIL.startswith("maqueta"):
        raise SystemExit("La maqueta virtual usa los umbrales de la maqueta: lanzar con VIQU_PERFIL=maqueta")
    perfil = PF.obtener()
    pron = cargar_pronosticador(perfil=perfil)
    capa = CapaCritica(registrar=registrar_alerta, pronosticador=pron)
    sem = Semaforo()
    altura = {nid: C.NODOS[nid]["altura_sensor_cm"] for nid in (N01, N03)}
    seq: dict = {}
    t0_real, ult_pub, ult_vig, tramo_prev = time.time(), -1e9, -1e9, None
    t0 = time.time()                                    # hora del dato = hora real (pantalla en vivo)
    resumen: dict = {}
    for t, tr, lect, h_real in recorrer(tramos or GUION, MaquetaVirtual(Geometria.desde_perfil(perfil))):
        espera = t0_real + t / factor - time.time()
        if espera > 0:
            time.sleep(espera)
        if tr.nombre != tramo_prev:
            eco(f"[{t:6.0f} s] tramo «{tr.nombre}»: bomba {tr.bomba:.0%}, lluvia {tr.lluvia_mm_min} mm/min"
                + (" · se abre el balde" if tr.balde else "") + (" · el aluvión arrastra N03" if tr.arrastre else ""))
            tramo_prev = tr.nombre
        capa.t_repetidor[N02] = t0 + t                  # el repetidor sigue vivo (la red no cayó)
        for reg in a_registros(lect, t, seq, altura, t0=t0):
            res = capa.procesar(reg)
            if res and reg["node_id"] == N03:
                p = res.get("pronostico") or {}
                if p.get("rojo") and not resumen.get("primer_pronostico_rojo_s"):
                    resumen["primer_pronostico_rojo_s"] = round(t, 1)
                if res["estado"] == "ROJO" and not resumen.get("primer_rojo_s"):
                    resumen["primer_rojo_s"] = round(t, 1)
        if t - ult_vig >= 5:
            capa.vigilar(t0 + t)
            ult_vig = t
        sem.mostrar(peor_estado(capa))
        if time.time() - ult_pub >= publicar_cada_s:
            estado_borde.publicar(estado_borde.instantanea(capa, pron, extra={"maqueta": {
                "tramo": tr.nombre, "t_s": round(t, 1), "nivel_real_cm": round(h_real, 2)}}))
            ult_pub = time.time()
    estado_borde.publicar(estado_borde.instantanea(capa, pron, extra={"maqueta": {"tramo": "fin", "t_s": round(t, 1)}}))
    if resumen.get("primer_pronostico_rojo_s") and resumen.get("primer_rojo_s"):
        resumen["anticipacion_s"] = round(resumen["primer_rojo_s"] - resumen["primer_pronostico_rojo_s"], 1)
    eco(f"Resumen: {resumen}")
    return resumen


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("accion", choices=("vivo", "guion"))
    ap.add_argument("--factor", type=float, default=1.0, help="vivo: veces más rápido que el tiempo real")
    ap.add_argument("--perfil", help="guion: perfil de maqueta cuya geometría se usa (p. ej. maqueta-economica)")
    a = ap.parse_args()
    if a.accion == "vivo":
        vivo(a.factor)
        return
    from comun import perfiles as PF
    geo = Geometria.desde_perfil(PF.obtener(a.perfil)) if a.perfil else Geometria()
    for tr in GUION:
        q = tr.bomba * geo.caudal_bomba_max_l_s
        print(f"{tr.nombre:13s} {tr.dur_s:4.0f} s  bomba {tr.bomba:4.0%} → {q:.2f} L/s, nivel de equilibrio "
              f"{geo.equilibrio_cm(q):5.1f} cm" + (f"  + balde de {geo.balde_l:g} L" if tr.balde else ""))


if __name__ == "__main__":
    main()
