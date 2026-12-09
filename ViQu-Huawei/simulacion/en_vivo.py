"""Terreno simulado en vivo: los dos nodos sensores (N01, N03), el repetidor (N02) y el gateway, al ritmo de un reloj.

  python -m simulacion.en_vivo --inicio 2026-11-08T12:00Z --situacion tormenta --factor 60
  python -m simulacion.en_vivo --inicio 2026-11-08T12:00Z --modo real               # 1:1: hora real y lluvia de CEAZA-Met
  python -m simulacion.en_vivo --inicio 2026-07-17T22:00Z --modo catastrofe --evento 2026-07-santa-gracia

Lo inicia simulacion/control.py (desde «Abrir app.exe» o la capa 1 de la app) con EDGE_DATOS = datos/vivo, así que
todo lo del gateway queda en esa carpeta. El sistema es edge: la decisión de alerta se toma aquí, en el gateway
(capa crítica), sin la central. Lo que corre:

  nodos y repetidor  RedSimulada (simulacion/lote.py): misma lógica del firmware y mismo modelo de enlace LoRa
  gateway            verificación de cada trama (gateway/ingesta.py), capa crítica con el registro firmado de
                     alertas (gateway/capa_critica.py), Bronze local en Parquet y cola persistente hacia la central
                     (gateway/reenvio.py, almacenar y reenviar)
  enlace a central   EnlaceLocal: la central está en este mismo equipo, así que la entrega llama a la misma función
                     que atiende POST /central/bronze (central/carga.cargar_registros). En terreno es HTTPS con mTLS.

La central (Bronze → Silver → Gold, modelo y app) corre en otro proceso: python -m central.pipeline vivo.

Reloj: hora del escenario = inicio + (tiempo real transcurrido) × factor; en el modo 1:1 es la hora real. El archivo
control.json (lo escribe la app) pausa, cambia el factor, desconecta nodos, corta el enlace a la central y cambia la
situación o el terreno (simulacion/terreno.py): el escenario se recalcula desde el minuto actual con el estado del suelo
de ese momento. En el modo 1:1 se lee CEAZA-Met cada 10 min. En una catástrofe se marca cada hito documentado al llegar
su hora (y se puede pausar en cada uno). El estado se publica en terreno.json.
"""
from __future__ import annotations

import argparse
import json
import os
import time

import pandas as pd

import config as C
from comun import archivos, proceso
from gateway.capa_critica import CapaCritica, registrar_alerta
from gateway.ingesta import Ingesta, guardar_bronze
from gateway import enlace as SAT
from gateway.reenvio import Cola, Reenviador
from simulacion import escenario
from simulacion import terreno as terreno_mod
from simulacion.lote import RedSimulada

CONTROL = C.DIR_VIVO / "control.json"
ESTADO = C.DIR_VIVO / "terreno.json"
VOLCAR_CADA_S = 2.0


def leer_control() -> dict:
    return archivos.leer_json(CONTROL)


def escribir_json(ruta, datos: dict) -> None:
    """Escritura atómica que aguanta lectores concurrentes (comun/archivos.py): un latido perdido no tumba la corrida."""
    if not archivos.escribir_json_atomico(ruta, datos):
        print(f"⚠ no se pudo publicar {ruta.name} en este latido (archivo tomado); se reintenta en el siguiente",
              flush=True)


class EnlaceLocal:
    """Enlace gateway → central cuando ambos están en el mismo equipo (piloto). Se puede «cortar» desde la app para ver
    el almacenar y reenviar: la cola crece y, al volver el enlace, se vacía sin perder ni duplicar nada."""

    def enviar(self, gateway: str, registros: list[dict]) -> int:
        if leer_control().get("sin_enlace"):
            raise ConnectionError("enlace con la central cortado (simulado)")
        from central.carga import cargar_registros
        return cargar_registros(registros, gateway)


class Escenario:
    """El escenario de la corrida y cómo se recalcula desde el minuto actual cuando cambia la situación, el terreno o
    llega lluvia nueva de CEAZA-Met (modo 1:1)."""

    def __init__(self, a, ctrl: dict):
        self.a = a
        self.modo, self.evento = a.modo, a.evento or None
        self.situacion = ctrl.get("situacion", a.situacion)
        self.terreno = terreno_mod.normalizar(ctrl.get("terreno"))
        self.clima, self.clima_error, self.ult_consulta = None, None, 0.0
        if self.modo == "real":
            self._consultar()
        self.df = escenario.generar_vivo(pd.Timestamp(a.inicio), a.horas, self.situacion, modo=self.modo,
                                         evento=self.evento, terreno=self.terreno, clima=self.clima)
        self.tormentas = self.df.attrs.get("tormentas", [])
        self.aluviones = {k: list(v) for k, v in self.df.attrs.get("aluviones", {}).items()}
        self.firma = self._firma(ctrl)

    def _consultar(self) -> None:
        from simulacion import clima_vivo
        self.ult_consulta = time.time()
        try:
            self.clima, self.clima_error = clima_vivo.leer(), None
        except Exception as e:                               # noqa: BLE001 — sin red: se sigue con lo último
            self.clima_error = f"{type(e).__name__}: {e}"[:200]

    def _firma(self, ctrl: dict) -> str:
        return json.dumps([ctrl.get("situacion", self.situacion), terreno_mod.normalizar(ctrl.get("terreno"))],
                          sort_keys=True)

    def revisar(self, red, i: int, ctrl: dict) -> bool:
        """¿Hay que recalcular desde el minuto i? Lo hace y devuelve True si cambió algo."""
        from simulacion import clima_vivo
        firma = self._firma(ctrl)
        nueva_lluvia = self.modo == "real" and time.time() - self.ult_consulta >= clima_vivo.CONSULTA_MIN * 60
        if firma == self.firma and not nueva_lluvia:
            return False
        if nueva_lluvia:
            self._consultar()
        sit_nueva = ctrl.get("situacion", self.situacion)
        desde_h = None
        if self.modo == "escenario":
            if sit_nueva != self.situacion:
                desde_h = 0.25                              # la nueva lluvia empieza en 15 min (hora del escenario)
            elif self.tormentas:                            # misma tormenta, a su hora original
                desde_h = (pd.Timestamp(self.tormentas[0]["inicio"]) - pd.Timestamp(int(red.epoch[i]), unit="s", tz="UTC")
                           ) / pd.Timedelta(hours=1)
        self.situacion, self.terreno, self.firma = sit_nueva, terreno_mod.normalizar(ctrl.get("terreno")), firma
        resto = red.n - i
        if resto < 60:
            return False
        inicial = {nid: {"theta": float(red.col[f"humedad_n{nid:02d}"][max(i - 1, 0)]),
                         "S": float(red.col[f"reservorio_n{nid:02d}"][max(i - 1, 0)])} for nid in escenario.PARAMS_SITIO}
        nuevo = escenario.generar_vivo(pd.Timestamp(int(red.epoch[i]), unit="s", tz="UTC"), resto / 60, self.situacion,
                                       modo=self.modo, evento=self.evento, terreno=self.terreno, clima=self.clima,
                                       inicial=inicial, tormenta_desde_h=desde_h)
        for c in nuevo.columns:
            if c in ("ts", "epoch") or c not in red.col:
                continue
            v = nuevo[c].to_numpy()[:resto]
            red.col[c][i:i + len(v)] = v
        if self.modo == "escenario":                     # la tormenta vigente, con su hora absoluta
            self.tormentas = nuevo.attrs.get("tormentas", [])
        for k, v in nuevo.attrs.get("aluviones", {}).items():   # los aluviones ya pasados se conservan
            pasados = [x for x in self.aluviones.get(k, []) if x["i_llegada"] < i]
            self.aluviones[k] = pasados + [{**x, "i_disparo": x["i_disparo"] + i, "i_llegada": x["i_llegada"] + i}
                                           for x in v]
        self.df.attrs["info"] = nuevo.attrs.get("info", self.df.attrs.get("info"))
        return True


def _pausar() -> None:
    c = leer_control()
    c["pausa"] = True
    escribir_json(CONTROL, c)


def main() -> None:
    ap = argparse.ArgumentParser(description="Terreno simulado en vivo (nodos, repetidor y gateway)")
    ap.add_argument("--inicio", required=True, help="hora al arrancar (UTC): hoy, o el inicio de la catástrofe")
    ap.add_argument("--horas", type=float, default=48)
    ap.add_argument("--situacion", choices=list(escenario.SITUACIONES), default="tormenta")
    ap.add_argument("--modo", choices=list(escenario.MODOS), default="escenario")
    ap.add_argument("--evento", default="", help="modo catastrofe: id de simulacion/catastrofes.json")
    ap.add_argument("--factor", type=float, default=60)
    ap.add_argument("--seq", default="", help="seq con que sigue cada nodo, p. ej. 1:5200,2:900,3:5100")
    a = ap.parse_args()
    if C.DATOS.resolve() != C.DIR_VIVO.resolve():
        raise SystemExit("Lanzar con EDGE_DATOS = datos/vivo (lo hace simulacion/control.py).")

    ctrl = leer_control()
    E = Escenario(a, ctrl)
    esc = E.df
    alertas = {"n": 0, "ultima": None}
    hitos = []
    if E.modo == "catastrofe":
        from simulacion import catastrofes
        hitos = [{**h, "ts_epoch": h["ts"].timestamp()} for h in catastrofes.cronologia(E.evento)]
    alcanzados: list[int] = []

    # respaldo satelital del gateway (gateway/enlace.py): con el 4G cortado, cada cambio de alerta sale al instante
    # por Iridium SBD y cada 15 min un resumen; las tramas completas esperan en la cola a que vuelva el 4G
    sat = SAT.Satelital(C.DATOS / "satelite_recibido.jsonl", disponible=lambda: not leer_control().get("sin_satelite"))
    sat_ultimo = {"resumen": None}

    def registrar(res: dict):
        alertas["n"] += 1
        alertas["ultima"] = registrar_alerta(res)
        if leer_control().get("sin_enlace"):
            sens = _estado_sensores(red)
            if res.get("node_id") in sens:            # el estado nuevo aún no queda en la capa crítica
                sens[res["node_id"]]["estado"] = res.get("estado", "GRIS")
            sat.enviar(SAT.TIPO_ALERTA, float(res.get("timestamp") or time.time()), sens)

    seq = {int(k): int(v) for k, v in (x.split(":") for x in a.seq.split(",") if x)}
    # el gateway simulado también pronostica con el modelo de borde (como el real): la pantalla del gateway y la
    # vigilancia de pérdida de señal lo usan
    from gateway.inferencia_borde import cargar_pronosticador
    red = RedSimulada(esc, Ingesta(archivo_seq=C.DATOS / "ultimo_seq.json"),
                      CapaCritica(registrar=registrar, pronosticador=cargar_pronosticador()), seq_inicial=seq)
    cola = Cola(C.DATOS / "cola_central")
    reenviador = Reenviador(cola, EnlaceLocal(), lote=1000, espera_s=1.0, espera_max_s=5.0)
    reenviador.start()
    contadores = {"recibidos": 0, "rechazados": 0, "duplicados": 0, "tramas_enviadas": 0, "perdidas_en_el_aire": 0}

    epoch = red.epoch
    tv = float(epoch[0]) - 60.0
    i, buf, rech = 0, [], []
    ult_real, ult_volcado = time.time(), 0.0
    ult_isoterma = 0.0
    estado = {"E": E, "hitos": hitos, "alcanzados": alcanzados}
    factor = 1.0 if E.modo == "real" else float(ctrl.get("factor", a.factor))   # por si se detiene antes del 1.er paso
    apagados = frozenset(int(x) for x in ctrl.get("apagados", []))
    while True:
        ctrl = leer_control() or ctrl
        if ctrl.get("detener") or not proceso.vivo(ctrl.get("padre")):
            break
        ahora = time.time()
        factor = 1.0 if E.modo == "real" else float(ctrl.get("factor", a.factor))
        if E.modo == "real":                               # 1:1: la hora de la simulación es la hora real
            tv = min(ahora, float(epoch[-1])) if not ctrl.get("pausa") else tv
        elif not ctrl.get("pausa") and i < red.n:
            tv += (ahora - ult_real) * factor
        ult_real = ahora
        if E.revisar(red, i, ctrl):
            esc = E.df
        red.falla_radar = terreno_mod.radares_con_falla(ctrl.get("terreno"))
        # isoterma del umbral regional del gateway simulado: la del escenario elegido; con clima real, el pronóstico
        if E.modo == "real":
            red.critica.isoterma.fijar(None)
            if ahora - ult_isoterma > 600:
                from central import fuentes
                red.critica.isoterma.actualizar(fuentes.isoterma_para_borde())
                ult_isoterma = ahora
        else:
            red.critica.isoterma.fijar(terreno_mod.cota_isoterma(E.terreno), "escenario simulado")
        apagados = frozenset(int(x) for x in ctrl.get("apagados", []))
        while i < red.n and epoch[i] <= tv:
            regs, mal, txs = red.paso(i, apagados)
            buf += regs
            rech += mal
            contadores["recibidos"] += len(regs)
            contadores["duplicados"] += sum(1 for m in mal if m.get("duplicado"))
            contadores["rechazados"] += sum(1 for m in mal if not m.get("duplicado"))
            contadores["tramas_enviadas"] += len(txs)
            contadores["perdidas_en_el_aire"] += sum(1 for tx in txs if not tx[3])
            i += 1
            for k, h in enumerate(hitos):                  # catástrofe: cada hito documentado al llegar su hora
                if k not in alcanzados and epoch[i - 1] >= h["ts_epoch"]:
                    alcanzados.append(k)
                    if ctrl.get("pausar_hitos"):
                        _pausar()
                        ctrl["pausa"] = True
            if ctrl.get("pausa"):
                break
        if ahora - ult_volcado >= VOLCAR_CADA_S:
            if buf or rech:
                guardar_bronze(buf, rech)                 # archivo local del gateway (Parquet)
                cola.agregar(buf)                         # y a la cola persistente hacia la central
                buf, rech = [], []
            red.ingesta.guardar()
            cada = C.SATELITE["resumen_cada_min"] * 60
            if ctrl.get("sin_enlace") and (sat_ultimo["resumen"] is None or tv - sat_ultimo["resumen"] >= cada):
                if sat.enviar(SAT.TIPO_RESUMEN, tv, _estado_sensores(red)):
                    sat_ultimo["resumen"] = tv
            estado["satelite"] = sat.estado
            _publicar(red, esc, a, i, tv, factor, ctrl, apagados, contadores, alertas, cola, reenviador, estado)
            ult_volcado = ahora
        if i >= red.n and cola.tamano() == 0:
            _publicar(red, esc, a, i, tv, factor, ctrl, apagados, contadores, alertas, cola, reenviador, estado,
                      terminado=True)
            time.sleep(1.0)                               # queda a la espera: la app puede reiniciar con otra situación
            continue
        time.sleep(0.2)
    if buf or rech:
        guardar_bronze(buf, rech)
        cola.agregar(buf)
    reenviador.detener()
    _publicar(red, esc, a, i, tv, factor, ctrl, apagados, contadores, alertas, cola, reenviador, estado, terminado=True,
              detenido=True)


def _estado_sensores(red) -> dict[int, dict]:
    """Lo que el gateway sabe de cada sensor (última trama recibida y su semáforo), para el mensaje satelital."""
    out = {}
    for nid, cfg in C.NODOS_BASE.items():
        if cfg["rol"] != "sensor":
            continue
        sc = red.critica.sensores.get(nid)
        ult = red.estado[nid].get("ultimo") or {}
        nivel = float(sc.kf.x[0]) if sc is not None and getattr(sc.kf, "x", None) is not None else None
        out[nid] = {"estado": sc.estado if sc else "GRIS", "nivel_cm": nivel,
                    "lluvia_mm_h": sc.lluvia_1h if sc else 0.0, "bateria_mv": ult.get("bateria_mv")}
    return out


def _publicar(red, esc, a, i, tv, factor, ctrl, apagados, contadores, alertas, cola, reenviador, estado: dict,
              terminado=False, detenido=False) -> None:
    E = estado["E"]
    j = min(max(i - 1, 0), red.n - 1)
    nodos = {}
    for nid, cfg in C.NODOS_BASE.items():
        e = red.estado[nid]
        s = f"n{nid:02d}"
        n = {"nombre": cfg["nombre"], "rol": cfg["rol"], "apagado": nid in apagados, "soc": round(e["soc"], 3),
             "seq": e["seq"], "modo_rapido": bool(tv < e["rapido_hasta"]), "ultimo": e.get("ultimo"),
             "falla_radar": nid in red.falla_radar}
        if cfg["rol"] == "sensor":
            sc = red.critica.sensores.get(nid)
            n |= {"estado_gateway": sc.estado if sc else "GRIS", "cable_cortado": bool(e["trip"]),
                  "real": {"nivel_cm": round(float(red.col[f"nivel_{s}"][j]), 1),
                           "lluvia_mm_h": round(float(red.col[f"lluvia_{s}"][j]), 2),
                           "humedad_pct": round(float(red.col[f"humedad_{s}"][j]), 1),
                           "vib_um_s": round(float(red.col[f"vib_{s}"][j]), 1),
                           "temp_c": round(float(red.col[f"temp_{s}"][j]), 1)}}
        nodos[str(nid)] = n
    from gateway import estado_borde                      # pantalla del gateway (datos/vivo/estado_borde.json)
    estado_borde.publicar(estado_borde.instantanea(red.critica, red.critica.pronosticador))
    if E.modo == "catastrofe":
        from simulacion import catastrofes
        nombre = catastrofes.eventos()[E.evento]["nombre"]
    elif E.modo == "real":
        nombre = escenario.MODOS["real"][0]
    else:
        nombre = escenario.SITUACIONES[E.situacion]["nombre"]
    escribir_json(ESTADO, {
        "t_real": time.time(), "pid": os.getpid(), "modo": E.modo, "evento": E.evento, "situacion": E.situacion,
        "situacion_nombre": nombre, "terreno": E.terreno, "terreno_texto": terreno_mod.resumen(E.terreno),
        "info": E.df.attrs.get("info"),
        "clima_error": E.clima_error, "hitos_alcanzados": sorted(estado["alcanzados"]),
        "inicio": pd.Timestamp(int(red.epoch[0]), unit="s", tz="UTC").isoformat(),
        "fin": pd.Timestamp(int(red.epoch[-1]), unit="s", tz="UTC").isoformat(),
        "t_virtual": min(tv, float(red.epoch[-1])), "progreso": round(i / red.n, 4), "factor": factor,
        "pausa": bool(ctrl.get("pausa")), "terminado": terminado, "detenido": detenido,
        "aluviones": [pd.Timestamp(int(red.epoch[min(x["i_llegada"], red.n - 1)]), unit="s", tz="UTC").isoformat()
                      for x in E.aluviones.get(1, [])],
        "nodos": nodos,
        "gateway": {**contadores, "alertas": alertas["n"], "ultima_alerta": alertas["ultima"]},
        "central": {"sin_enlace": bool(ctrl.get("sin_enlace")), "sin_satelite": bool(ctrl.get("sin_satelite")),
                    "camino": SAT.camino(bool(ctrl.get("sin_enlace")), bool(ctrl.get("sin_satelite"))),
                    "satelite": estado.get("satelite", {}), "pendientes": cola.tamano(), **reenviador.estado},
    })


if __name__ == "__main__":
    main()
