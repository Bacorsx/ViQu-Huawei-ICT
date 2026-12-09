"""Gateway Edge sobre Reticulum (OE1/OE2): recibe la telemetría de la malla.

  Simulación (con simulacion/medio_lora.py corriendo):
    python -m gateway.rns_gateway sim --t0-virtual ... --t0-real ... --factor 60
  Terreno (T-Beam con firmware RNode por USB):
    python -m gateway.rns_gateway terreno --puerto /dev/ttyUSB0

Qué hace:
  * Destino SINGLE  edgeiot.telemetria  (identidad persistente; su hash se fija en los nodos).
  * Por cada paquete: verifica el MAC del nodo y la secuencia, registra RSSI/SNR/saltos,
    lo pasa a la capa crítica (Kalman + semáforo, sub-segundo) y lo acumula para Bronze.
  * Cambios de estado de cada sensor: quedan en el registro de alertas para el operador autorizado
    (apoyo a la decisión para el COGRID / SENAPRED). No se difunden a la población ni por la malla.
  * Escucha los anuncios edgeiot.nodo.* para conocer las identidades de la malla.

Enlaces: los nodos sensores y el repetidor solo hablan LoRa sobre Reticulum. El gateway es el único equipo con un
enlace alternativo, hacia la central: UN solo camino de datos, la cola persistente por HTTPS con mTLS 1.3
(gateway/reenvio.py, EDGE_CENTRAL_URL). Reticulum queda solo en la malla LoRa.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import threading
import time
from pathlib import Path

import RNS

import config as C
from comun import telemetria as T
from gateway.capa_critica import CapaCritica, registrar_alerta
from gateway.ingesta import Ingesta, guardar_bronze
from gateway.reenvio import Cola, Reenviador, enlace_desde_entorno

DIR_RNS = C.DATOS / "rns_gateway"


CONFIG_SIM = """[reticulum]
  enable_transport = No
  share_instance = No
  panic_on_interface_error = No

[logging]
  loglevel = 4

[interfaces]
  [[Medio LoRa virtual]]
    type = LoRaVirtualInterface
    enabled = yes
    medio = {medio}
    radio_id = 0
    sf = {sf}
"""
CONFIG_TERRENO = """[reticulum]
  enable_transport = No
  share_instance = Yes
  panic_on_interface_error = No

[logging]
  loglevel = 3

[interfaces]
  [[RNode T-Beam]]
    type = RNodeInterface
    enabled = yes
    port = {puerto}
    frequency = {frecuencia}
    bandwidth = {bw}
    txpower = {potencia}
    spreadingfactor = {sf}
    codingrate = {cr}
"""
def config_terreno(puerto: str) -> str:
    """Reticulum del gateway: solo la RNode de la malla LoRa (los datos a la central van por HTTPS, gateway/reenvio.py)."""
    return CONFIG_TERRENO.format(puerto=puerto, frecuencia=int(C.LORA["frecuencia_mhz"] * 1e6),
                                 bw=int(C.LORA["ancho_banda_khz"] * 1000), potencia=C.LORA["potencia_dbm"], sf=C.LORA["sf"],
                                 cr=C.LORA["cr"])


class Reloj:
    """Tiempo virtual en simulación (acelerado), real en terreno."""

    def __init__(self, t0_virtual=None, t0_real=None, factor=1.0):
        self.t0v, self.t0r, self.f = t0_virtual, t0_real, factor

    def ahora(self) -> float:
        if self.t0v is None:
            return time.time()
        return self.t0v + (time.time() - self.t0r) * self.f

    def segundos_reales(self, virtuales: float) -> float:
        return virtuales / self.f


def enlaces_en_linea() -> dict:
    """Latido local: qué interfaces están arriba; así se distingue "sin 4G" de "gateway caído"."""
    return {str(i): bool(i.online) for i in RNS.Transport.interfaces}


class Gateway:
    def __init__(self, reloj: Reloj, anuncio_cada_v: float, prueba: bool = False):
        self.reloj = reloj
        self.anuncio_cada_v = anuncio_cada_v
        self.ingesta = Ingesta()
        # almacenar y reenviar hacia la central: único enlace alternativo de la red (EDGE_CENTRAL_URL, mTLS 1.3)
        self.cola = Cola()
        self.reenviador = Reenviador(self.cola, enlace_desde_entorno())
        self.reenviador.start()
        # pronóstico en el borde (Orange Pi AIpro / Atlas con Ascend, o CPU): None si no hay modelo de borde exportado
        from gateway.inferencia_borde import cargar_pronosticador
        from gateway.huawei_iotda import publicador_desde_entorno
        self.pronosticador = cargar_pronosticador()
        self.critica = CapaCritica(registrar=self.registrar, pronosticador=self.pronosticador)
        # la isoterma pronosticada que baja la central en cada respuesta (si no llega: la conservadora)
        self.reenviador.al_isoterma = self.critica.isoterma.actualizar
        self.lock_critica = threading.Lock()             # la capa crítica la usan el hilo de recepción y el de vigilancia
        # Huawei Cloud IoTDA (opcional): copia de estados y configuración del sitio desde la sombra del dispositivo
        self.iotda = publicador_desde_entorno(al_configurar=self._configurar_desde_nube)
        from gateway.semaforo_local import Semaforo, peor_estado
        self.semaforo, self._peor = Semaforo(), peor_estado    # torre de LED local (VIQU_SEMAFORO)
        self.buf, self.rech = [], []
        self.lock = threading.Lock()
        self.contadores = {"recibidos": 0, "rechazados": 0, "duplicados": 0, "alertas": 0}
        self.nodos_anunciados = {}

        ident_path = DIR_RNS / "identidad_gateway"
        if ident_path.exists():
            self.identidad = RNS.Identity.from_file(str(ident_path))
        else:
            self.identidad = RNS.Identity()
            self.identidad.to_file(str(ident_path))
        self.destino = RNS.Destination(self.identidad, RNS.Destination.IN, RNS.Destination.SINGLE, "edgeiot", "telemetria")
        self.destino.set_packet_callback(self.al_recibir)
        # Prueba de entrega solo para las tramas críticas (cable cortado o geófono rojo), que el nodo reintenta hasta
        # recibirla; las demás van sin prueba para no ocupar el aire (docs/RETICULUM.md §7)
        self.por_probar: set[bytes] = set()
        self.destino.set_proof_strategy(RNS.Destination.PROVE_APP)
        self.destino.set_proof_requested_callback(self.pedir_prueba)
        self.aspect_filter = None          # recibe todos los anuncios; se filtran por app_data
        RNS.Transport.register_announce_handler(self)
        (C.DATOS / "hash_gateway.txt").write_text(self.destino.hash.hex())
        RNS.log(f"Gateway: destino edgeiot.telemetria = {self.destino.hash.hex()}", RNS.LOG_NOTICE)

    # anuncios de los nodos (edgeiot.nodo.sensor / edgeiot.nodo.repetidor)
    def _configurar_desde_nube(self, props: dict):
        """Propiedades deseadas de IoTDA → comun/sitio.aplicar_remoto (validadas; solo parámetros, nunca un estado)."""
        from comun.sitio import aplicar_remoto
        with self.lock_critica:
            ok, err = aplicar_remoto(props, self.critica)
        print(("Configuración desde la nube aplicada: " if ok else "Configuración desde la nube RECHAZADA: ")
              + ", ".join(sorted(props)) + ("" if ok else " · " + "; ".join(err)), flush=True)
        return ok, err

    def received_announce(self, destination_hash, announced_identity, app_data):
        if app_data and app_data.startswith(b"N"):
            nombre, _, rol = app_data.decode(errors="replace").partition("|")
            self.nodos_anunciados[nombre] = {"hash": destination_hash.hex(), "rol": rol, "t": self.reloj.ahora(),
                                             "saltos": RNS.Transport.hops_to(destination_hash)}

    def al_recibir(self, data, packet):
        r1 = lambda v: None if v is None else round(float(v), 1)
        meta = {"rx_epoch": self.reloj.ahora(), "rssi_dbm": r1(packet.rssi), "snr_db": r1(packet.snr),
                "saltos": packet.hops, "bytes_aire": len(packet.raw)}
        reg, mal = self.ingesta.procesar(bytes(data), meta)
        if (reg or (mal and mal.get("duplicado"))) and T.es_critica(bytes(data)):   # MAC ya verificado
            self.por_probar.add(packet.packet_hash)          # también el reintento duplicado: su prueba pudo perderse
        with self.lock:
            if mal:
                self.contadores["duplicados" if mal.get("duplicado") else "rechazados"] += 1
                self.rech.append(mal)
                if not mal.get("duplicado"):
                    RNS.log(f"Rechazado: {mal['motivo']}", RNS.LOG_WARNING)
                return
            self.contadores["recibidos"] += 1
            self.buf.append(reg)
        with self.lock_critica:
            r = self.critica.procesar(reg)
            self.semaforo.mostrar(self._peor(self.critica))   # el LED cambia con la misma trama
        if r and self.iotda is not None:
            self.iotda.publicar(r)
        if r:
            RNS.log(f"N{reg['node_id']:02d} seq {reg['seq']} nivel {r['nivel_kf']} cm {r['estado']} "
                    f"RSSI {reg['rssi_dbm']} SNR {reg['snr_db']} saltos {reg['saltos']} ({r['ms'] + reg['proc_ms']:.2f} ms)",
                    RNS.LOG_INFO)

    def pedir_prueba(self, packet) -> bool:
        """Reticulum pregunta, después de entregar el paquete, si debe devolver la prueba de entrega."""
        if packet.packet_hash in self.por_probar:
            self.por_probar.discard(packet.packet_hash)
            return True
        return False

    def registrar(self, res: dict):
        """Cambio de estado de un sensor: queda en el registro de alertas para el operador autorizado."""
        self.contadores["alertas"] += 1
        reg = registrar_alerta(res, {"t_registro": self.reloj.ahora()})     # registro encadenado con HMAC
        RNS.log(f"ALERTA (operador): {reg['mensaje']}", RNS.LOG_NOTICE)

    def volcar(self):
        with self.lock:
            buf, rech, self.buf, self.rech = self.buf, self.rech, [], []
        if buf or rech:
            guardar_bronze(buf, rech)
            self.cola.agregar(buf)                # y a la cola persistente hacia la central (gateway/reenvio.py)
        self.ingesta.guardar()                    # último seq de cada nodo (sobrevive a un reinicio)
        estado = {"t": self.reloj.ahora(), "hash": self.destino.hash.hex(), **self.contadores,
                  "nodos_anunciados": self.nodos_anunciados, "interfaces": enlaces_en_linea(),
                  "central": {"pendientes": self.cola.tamano(), **self.reenviador.estado}}
        (C.DATOS / "estado_gateway.json").write_text(json.dumps(estado, indent=1))
        # pantalla del gateway: semáforo, pronóstico y explicación por sensor (gateway/estado_borde.py). En el mismo
        # equipo la lee la central del archivo; con la central en otro equipo la lleva el reenviador (mTLS)
        from gateway import estado_borde
        with self.lock_critica:
            inst = estado_borde.instantanea(self.critica, self.pronosticador)
        estado_borde.publicar(inst)
        self.reenviador.borde = inst

    def correr(self, duracion_v: float | None, volcar_cada_s: float | None = None):
        # en la maqueta los escenarios duran segundos: la pantalla del gateway se refresca cada 1 s
        volcar_cada_s = volcar_cada_s or (1.0 if C.PERFIL.startswith("maqueta") else 5.0)
        t_fin = self.reloj.ahora() + duracion_v if duracion_v else None
        ult_anuncio, ult_volcado, ult_vigilancia = -1e18, time.time(), time.time()
        while t_fin is None or self.reloj.ahora() < t_fin:
            if time.time() - ult_vigilancia >= 5.0:      # sensores que callaron (pérdida de señal), lleguen o no tramas
                with self.lock_critica:
                    self.critica.vigilar(self.reloj.ahora())
                    self.semaforo.mostrar(self._peor(self.critica))
                ult_vigilancia = time.time()
            if self.reloj.ahora() - ult_anuncio >= self.anuncio_cada_v:
                self.destino.announce(app_data=b"edgeiot-gw")
                ult_anuncio = self.reloj.ahora()
            if time.time() - ult_volcado >= volcar_cada_s:
                self.volcar()
                ult_volcado = time.time()
            time.sleep(0.05)
        self.volcar()


def preparar_config(a) -> str:
    DIR_RNS.mkdir(parents=True, exist_ok=True)
    (DIR_RNS / "interfaces").mkdir(exist_ok=True)
    if a.modo == "sim":
        shutil.copy(Path(__file__).parent / "rns_interfaces" / "LoRaVirtualInterface.py", DIR_RNS / "interfaces")
        cfg = CONFIG_SIM.format(medio=a.medio, sf=C.LORA["sf"])
    else:
        if C.usa_clave_de_prueba() and not getattr(a, "permitir_clave_prueba", False):
            raise SystemExit("La clave maestra es la de prueba del repositorio: cualquiera podría falsificar telemetría.\n"
                             "Definir EDGE_CLAVE_MAESTRA (32 hex: python -m gateway.aprovisionar sugiere una nueva)\n"
                             "y reaprovisionar los nodos (python -m gateway.aprovisionar), o usar --permitir-clave-prueba en un banco de pruebas.")
        cfg = config_terreno(a.puerto)
    (DIR_RNS / "config").write_text(cfg)
    return str(DIR_RNS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["sim", "terreno"])
    ap.add_argument("--medio", default="127.0.0.1:47000")
    ap.add_argument("--puerto", default="/dev/ttyUSB0")
    ap.add_argument("--t0-virtual", type=float)
    ap.add_argument("--t0-real", type=float)
    ap.add_argument("--factor", type=float, default=1.0)
    ap.add_argument("--anuncio-cada", type=float, default=1800, help="segundos (virtuales) entre anuncios")
    ap.add_argument("--duracion", type=float, help="segundos (virtuales) a correr")
    ap.add_argument("--solo-hash", action="store_true", help="crea la identidad, imprime el hash y sale")
    ap.add_argument("--permitir-clave-prueba", action="store_true",
                    help="terreno: acepta la clave maestra de prueba (solo banco de pruebas, nunca instalado)")
    a = ap.parse_args()
    RNS.Reticulum(preparar_config(a), loglevel=RNS.LOG_NOTICE if a.solo_hash else None)
    reloj = Reloj(a.t0_virtual, a.t0_real, a.factor) if a.modo == "sim" else Reloj()
    gw = Gateway(reloj, a.anuncio_cada)
    if a.solo_hash:
        print(gw.destino.hash.hex())
        return
    if a.modo == "sim" and a.t0_real:
        while time.time() < a.t0_real:
            time.sleep(0.05)
    gw.correr(a.duracion)


if __name__ == "__main__":
    main()
