# Interfaz personalizada de Reticulum para conectar el gateway al medio LoRa
# virtual de la simulación (simulacion/medio_lora.py). En terreno se reemplaza
# por la RNodeInterface estándar con un T-Beam en firmware RNode: el resto del
# gateway no cambia.
#
# Reticulum la carga desde la carpeta "interfaces" de su configuración:
#
#   [[Medio LoRa virtual]]
#     type = LoRaVirtualInterface
#     enabled = yes
#     medio = 127.0.0.1:47000
#     radio_id = 0
#     sf = 10
import socket
import struct
import threading

import RNS
from RNS.Interfaces.Interface import Interface


class LoRaVirtualInterface(Interface):
    DEFAULT_IFAC_SIZE = 8

    def __init__(self, owner, configuration):
        super().__init__()
        c = Interface.get_config_obj(configuration)
        self.name = c["name"]
        self.owner = owner
        host, puerto = c.get("medio", "127.0.0.1:47000").split(":")
        self.medio = (host, int(puerto))
        self.radio_id = int(c.get("radio_id", 0))
        sf, bw, cr = int(c.get("sf", 10)), 125000, 5
        self.bitrate = sf * ((4.0 / cr) / (2 ** sf / (bw / 1000))) * 1000
        self.HW_MTU = 508
        self.reports_phy_stats = True      # Transport copia RSSI/SNR a cada paquete
        self.r_stat_rssi = None
        self.r_stat_snr = None
        self.r_stat_q = None
        self.online = False
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.sendto(b"H" + bytes([self.radio_id]), self.medio)
        threading.Thread(target=self._recibir, daemon=True).start()
        self.online = True

    def _recibir(self):
        while True:
            try:
                data, _ = self.sock.recvfrom(1024)
            except OSError:
                break
            if len(data) > 9 and data[:1] == b"R":
                rssi, snr = struct.unpack(">ff", data[1:9])
                self.r_stat_rssi, self.r_stat_snr = rssi, snr
                self.process_incoming(data[9:])

    def process_incoming(self, data):
        self.rxb += len(data)
        self.owner.inbound(data, self)

    def process_outgoing(self, data):
        if self.online:
            self.sock.sendto(b"T" + bytes([self.radio_id]) + data, self.medio)
            self.txb += len(data)

    def should_ingress_limit(self):
        return False

    def __str__(self):
        return f"LoRaVirtualInterface[{self.name}]"


interface_class = LoRaVirtualInterface
