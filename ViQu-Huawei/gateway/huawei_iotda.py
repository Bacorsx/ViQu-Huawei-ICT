"""Huawei Cloud IoTDA (MQTT sobre TLS, puerto 8883): copia de los estados y GESTIÓN del gateway desde la nube.

  * Subida: cada resultado de la capa crítica como propiedades del dispositivo.
  * Bajada (sombra del dispositivo): al conectarse, el gateway pide su sombra y aplica las propiedades DESEADAS; además
    atiende los «properties/set» que mande la plataforma. Solo acepta `sitio` (el contenido de un sitios/<id>.json) e
    `isoterma` (pronóstico), validados con comun/sitio.aplicar_remoto (docs/MANUAL_SITIOS.md §5). Así se cambia la
    configuración de un sitio sin ir a terreno. La decisión del semáforo sigue en el gateway: la nube no puede poner
    un estado, solo parámetros validados.
  * Autenticación: certificado X.509 del dispositivo (recomendado: VIQU_IOTDA_CERT y VIQU_IOTDA_CERT_CLAVE, rutas a
    archivos PEM) o, si no hay certificado, secreto del dispositivo (VIQU_IOTDA_SECRET). Verificar el formato del
    client_id para X.509 en la guía de IoTDA de la versión contratada.

No reemplaza el enlace principal gateway → central (HTTPS con mTLS 1.3, gateway/reenvio.py): es un segundo destino para
quien opere en Huawei Cloud (región LA-Santiago). Si la librería paho-mqtt no está instalada o faltan las variables de
entorno, el gateway funciona igual, sin esta copia.

Autenticación por secreto de dispositivo, según la documentación de IoTDA:
  client_id = <device_id>_0_0_<AAAAMMDDHH>        (hora UTC; 0 = autenticación por secreto, 0 = sin verificar la hora)
  usuario   = <device_id>
  clave     = HMAC-SHA256(clave = AAAAMMDDHH, mensaje = secreto)  en hexadecimal
Tema de propiedades: $oc/devices/<device_id>/sys/properties/report

Variables de entorno: VIQU_IOTDA_HOST, VIQU_IOTDA_DEVICE, VIQU_IOTDA_SECRET (el secreto nunca va en config.py).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import datetime, timezone

import config as C

CAMPOS = ("estado", "nivel_kf", "subida_15min", "lluvia_1h", "vib_nivel", "confirmado", "prob_flujo_regional")


def credenciales(device_id: str, secreto: str, ahora: datetime | None = None) -> dict:
    hora = (ahora or datetime.now(timezone.utc)).strftime("%Y%m%d%H")
    clave = hmac.new(hora.encode(), secreto.encode(), hashlib.sha256).hexdigest()
    return {"client_id": f"{device_id}_0_0_{hora}", "usuario": device_id, "clave": clave}


def tema(device_id: str) -> str:
    return f"$oc/devices/{device_id}/sys/properties/report"


def temas_bajada(device_id: str) -> dict:
    b = f"$oc/devices/{device_id}/sys"
    return {"set": f"{b}/properties/set/#", "set_resp": f"{b}/properties/set/response/request_id={{}}",
            "sombra_pedir": f"{b}/shadow/get/request_id={{}}", "sombra_resp": f"{b}/shadow/get/response/#"}


def propiedades_deseadas(tema_msg: str, cuerpo: dict) -> dict:
    """Propiedades que la nube quiere en el gateway, de un «properties/set» o de la respuesta de la sombra."""
    props = {}
    if "/properties/set/" in tema_msg:
        for s in cuerpo.get("services") or []:
            props.update(s.get("properties") or {})
    elif "/shadow/get/response/" in tema_msg:
        for s in cuerpo.get("shadow") or []:
            props.update(((s.get("desired") or {}).get("properties")) or {})
    return props


def request_id(tema_msg: str) -> str:
    return tema_msg.rsplit("request_id=", 1)[-1] if "request_id=" in tema_msg else ""


def carga(res: dict, servicio: str | None = None) -> str:
    """Mensaje de propiedades de IoTDA con el resultado de la capa crítica de un sensor."""
    props = {k: res.get(k) for k in CAMPOS if k in res}
    props["node_id"] = res["node_id"]
    props["sin_senal"] = bool(res.get("sin_senal"))
    p = res.get("pronostico") or {}
    if "rojo" in p:
        props["pronostico_rojo"] = p["rojo"]
        props["pronostico_horizonte_min"] = p.get("horizonte_min")
    hora = datetime.fromtimestamp(res["timestamp"], timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return json.dumps({"services": [{"service_id": servicio or C.HUAWEI["iotda"]["servicio"],
                                     "properties": props, "event_time": hora}]}, default=str)


class PublicadorIoTDA:
    def __init__(self, servidor: str, device_id: str, secreto: str = "", puerto: int = 8883,
                 cert: str | None = None, cert_clave: str | None = None, al_configurar=None):
        import ssl
        import paho.mqtt.client as mqtt                      # noqa: PLC0415 — dependencia opcional
        self.device_id, self.secreto = device_id, secreto
        self.al_configurar = al_configurar                   # callable(props) -> (ok, errores)
        self.registro: list[dict] = []                       # últimas configuraciones recibidas (para el estado)
        cred = credenciales(device_id, secreto or "x509")
        try:
            self.cli = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cred["client_id"])
        except AttributeError:                               # paho-mqtt < 2
            self.cli = mqtt.Client(client_id=cred["client_id"])
        if cert:                                             # X.509: el certificado autentica, sin secreto compartido
            self.cli.username_pw_set(device_id)
            self.cli.tls_set(certfile=cert, keyfile=cert_clave, cert_reqs=ssl.CERT_REQUIRED)
        else:
            self.cli.username_pw_set(cred["usuario"], cred["clave"])
            self.cli.tls_set(cert_reqs=ssl.CERT_REQUIRED)
        self.cli.on_connect = self._conectado
        self.cli.on_message = self._mensaje
        self.cli.connect_async(servidor, puerto, keepalive=120)
        self.cli.loop_start()

    def _conectado(self, cli, *_a, **_k):
        t = temas_bajada(self.device_id)
        cli.subscribe(t["set"], qos=1)
        cli.subscribe(t["sombra_resp"], qos=1)
        cli.publish(t["sombra_pedir"].format(f"viqu{int(datetime.now(timezone.utc).timestamp())}"),
                    json.dumps({"service_id": C.HUAWEI["iotda"]["servicio"]}), qos=1)

    def _mensaje(self, cli, _u, msg):
        try:
            cuerpo = json.loads(msg.payload.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return
        self.recibir(msg.topic, cuerpo)

    def recibir(self, tema_msg: str, cuerpo: dict) -> tuple[bool, list[str]]:
        """Aplica la configuración que bajó la nube y, si fue un «properties/set», responde a la plataforma."""
        props = propiedades_deseadas(tema_msg, cuerpo if isinstance(cuerpo, dict) else {})
        ok, err = (True, []) if not props else (self.al_configurar(props) if self.al_configurar else (False, ["sin capa"]))
        self.registro = (self.registro + [{"t": datetime.now(timezone.utc).isoformat(), "props": sorted(props),
                                           "ok": ok, "errores": err[:5]}])[-20:]
        if "/properties/set/" in tema_msg:
            resp = {"result_code": 0 if ok else 1, "result_desc": "aplicado" if ok else "; ".join(err)[:200]}
            try:
                self.cli.publish(temas_bajada(self.device_id)["set_resp"].format(request_id(tema_msg)),
                                 json.dumps(resp, ensure_ascii=False), qos=1)
            except Exception:                                # noqa: BLE001
                pass
        return ok, err

    def publicar(self, res: dict) -> None:
        try:
            self.cli.publish(tema(self.device_id), carga(res), qos=1)
        except Exception:                                    # noqa: BLE001 — la copia nunca frena la capa crítica
            pass


def publicador_desde_entorno(al_configurar=None) -> PublicadorIoTDA | None:
    servidor = C.HUAWEI["iotda"]["servidor"]
    device, secreto = C.HUAWEI["iotda"]["device_id"], os.environ.get("VIQU_IOTDA_SECRET", "")
    cert, cert_clave = os.environ.get("VIQU_IOTDA_CERT"), os.environ.get("VIQU_IOTDA_CERT_CLAVE")
    if not (servidor and device and (secreto or cert)):
        return None
    try:
        return PublicadorIoTDA(servidor, device, secreto, C.HUAWEI["iotda"]["puerto"], cert=cert, cert_clave=cert_clave,
                               al_configurar=al_configurar)
    except ImportError:
        return None
