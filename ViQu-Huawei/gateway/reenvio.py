"""Reenvío diferido gateway → central (almacenar y reenviar), con mTLS 1.3 y fijación del certificado.

El gateway alerta solo, sin la central. Lo que recibe se guarda además en una COLA PERSISTENTE (NDJSON + cursor en disco)
y un hilo la entrega a la central por lotes cuando hay enlace (4G/5G o la red de la sede: el único enlace alternativo de
la red). Si el enlace o el gateway se caen, nada se pierde: al volver, sigue desde el cursor. La central descarta los
repetidos por (node_id, seq), así que reenviar un lote dos veces no duplica nada.

Seguridad del enlace (diagnóstico p. 14, Ley 21.459):
  * TLS 1.3 como mínimo;
  * autenticación mutua: el gateway presenta su certificado de cliente (EDGE_CENTRAL_CERT / EDGE_CENTRAL_CLAVE) y valida
    el de la central con la CA del proyecto (EDGE_CENTRAL_CA);
  * fijación: además, la huella SHA-256 del certificado de la central debe ser la configurada (EDGE_CENTRAL_HUELLA). Una
    CA comprometida o un certificado emitido a otro no bastan para recibir los datos.
Sin EDGE_CENTRAL_URL no se envía nada (piloto con gateway y central en el mismo equipo): la cola solo se acumula.

Bajada: la respuesta de la central puede traer la isoterma 0 °C pronosticada ("isoterma": {"serie", "fuente"});
el reenviador se la pasa a la capa crítica (al_isoterma). Si no llega, el gateway usa la conservadora.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import ssl
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import config as C

DIR_COLA = C.DATOS / "cola_central"


class Cola:
    """Cola persistente: `cola.ndjson` (solo se agregan líneas) y `cursor` (bytes ya entregados)."""

    def __init__(self, carpeta: Path = DIR_COLA):
        self.dir = Path(carpeta)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.archivo, self.cursor_f = self.dir / "cola.ndjson", self.dir / "cursor"
        self.lock = threading.Lock()

    def agregar(self, registros: list[dict]) -> None:
        if not registros:
            return
        with self.lock, open(self.archivo, "a", encoding="utf-8") as f:
            for r in registros:
                f.write(json.dumps(r, ensure_ascii=False, default=float) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def _cursor(self) -> int:
        try:
            return int(self.cursor_f.read_text())
        except (OSError, ValueError):
            return 0

    def pendientes(self, maximo: int) -> tuple[list[dict], int]:
        """Hasta `maximo` registros desde el cursor y la posición en que terminan."""
        with self.lock:
            if not self.archivo.exists():
                return [], 0
            with open(self.archivo, "rb") as f:
                f.seek(self._cursor())
                regs, fin = [], f.tell()
                for linea in f:
                    if not linea.endswith(b"\n"):        # línea a medio escribir: queda para la próxima vez
                        break
                    regs.append(json.loads(linea))
                    fin = f.tell()
                    if len(regs) >= maximo:
                        break
            return regs, fin

    def confirmar(self, fin: int) -> None:
        """La central recibió hasta `fin`: avanza el cursor (escritura atómica) y compacta si se vació."""
        with self.lock:
            tmp = self.cursor_f.with_suffix(".tmp")
            tmp.write_text(str(fin))
            os.replace(tmp, self.cursor_f)
            if self.archivo.exists() and fin >= self.archivo.stat().st_size:
                self.archivo.unlink()
                self.cursor_f.write_text("0")

    def tamano(self) -> int:
        """Registros pendientes (para el estado del gateway)."""
        regs, _ = self.pendientes(10 ** 9)
        return len(regs)


class HuellaNoCoincide(ssl.SSLError):
    pass


def contexto_tls(ca: str | None, cert: str | None, clave: str | None) -> ssl.SSLContext:
    ctx = ssl.create_default_context(cafile=ca) if ca else ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    if cert:
        ctx.load_cert_chain(cert, clave)                    # mTLS: certificado de cliente del gateway
    return ctx


def huella(der: bytes) -> str:
    return hashlib.sha256(der).hexdigest()


class Enlace:
    """POST de lotes a la central. url: https://central:8443 (o http:// solo en pruebas locales)."""

    def __init__(self, url: str, ca=None, cert=None, clave=None, huella_sha256: str | None = None, timeout: float = 20):
        self.u = urlparse(url)
        self.timeout = timeout
        self.huella = (huella_sha256 or "").replace(":", "").lower() or None
        self.ctx = contexto_tls(ca, cert, clave) if self.u.scheme == "https" else None
        self.isoterma: dict | None = None      # último pronóstico de isoterma que bajó la central en una respuesta

    def _bajada(self, datos: bytes) -> dict:
        try:
            d = json.loads(datos or b"{}")
        except ValueError:
            return {}
        if isinstance(d, dict) and isinstance(d.get("isoterma"), dict):
            self.isoterma = d["isoterma"]
        return d if isinstance(d, dict) else {}

    def enviar(self, gateway: str, registros: list[dict]) -> int:
        """Devuelve cuántos aceptó la central; lanza una excepción si no se pudo entregar."""
        if self.ctx is not None:
            c = http.client.HTTPSConnection(self.u.hostname, self.u.port or 443, timeout=self.timeout, context=self.ctx)
            c.connect()
            if self.huella and huella(c.sock.getpeercert(binary_form=True)) != self.huella:
                c.close()
                raise HuellaNoCoincide("el certificado de la central no es el fijado: no se envían datos")
        else:
            c = http.client.HTTPConnection(self.u.hostname, self.u.port or 80, timeout=self.timeout)
        cuerpo = json.dumps({"gateway": gateway, "registros": registros}, ensure_ascii=False, default=float).encode()
        c.request("POST", (self.u.path.rstrip("/") or "") + "/central/bronze", cuerpo, {"Content-Type": "application/json"})
        r = c.getresponse()
        datos = r.read()
        c.close()
        if r.status != 200:
            raise ConnectionError(f"la central respondió {r.status}")
        return int(self._bajada(datos).get("aceptados", 0))

    def enviar_borde(self, gateway: str, instantanea: dict) -> None:
        """Pantalla del gateway (gateway/estado_borde.py) → POST /central/borde, por el mismo canal mTLS."""
        if self.ctx is not None:
            c = http.client.HTTPSConnection(self.u.hostname, self.u.port or 443, timeout=self.timeout, context=self.ctx)
            c.connect()
            if self.huella and huella(c.sock.getpeercert(binary_form=True)) != self.huella:
                c.close()
                raise HuellaNoCoincide("el certificado de la central no es el fijado: no se envían datos")
        else:
            c = http.client.HTTPConnection(self.u.hostname, self.u.port or 80, timeout=self.timeout)
        cuerpo = json.dumps({"gateway": gateway, "estado": instantanea}, ensure_ascii=False, default=float).encode()
        c.request("POST", (self.u.path.rstrip("/") or "") + "/central/borde", cuerpo, {"Content-Type": "application/json"})
        r = c.getresponse()
        datos = r.read()
        c.close()
        if r.status != 200:
            raise ConnectionError(f"la central respondió {r.status}")
        self._bajada(datos)


def enlace_desde_entorno() -> Enlace | None:
    url = os.environ.get("EDGE_CENTRAL_URL")
    if not url:
        return None
    e = os.environ.get
    return Enlace(url, e("EDGE_CENTRAL_CA"), e("EDGE_CENTRAL_CERT"), e("EDGE_CENTRAL_CLAVE"), e("EDGE_CENTRAL_HUELLA"))


class Reenviador(threading.Thread):
    """Hilo que vacía la cola hacia la central con reintentos (espera creciente, hasta 10 min)."""

    def __init__(self, cola: Cola, enlace: Enlace | None, gateway: str = "GW01", lote: int = 500, espera_s: float = 15,
                 espera_max_s: float = 600, al_isoterma=None):
        super().__init__(daemon=True)
        self.cola, self.enlace, self.gateway, self.lote, self.espera = cola, enlace, gateway, lote, espera_s
        self.espera_max = espera_max_s
        self.estado = {"entregados": 0, "ultimo_ok": None, "ultimo_error": None}
        self._parar = threading.Event()
        self.borde: dict | None = None          # última pantalla del gateway por enviar (la más reciente reemplaza)
        self._borde_enviado_t = None
        self.al_isoterma = al_isoterma           # callable(dict): pronóstico de isoterma que bajó la central
        self._isoterma_vista = None

    def entregar_bajada(self) -> None:
        iso = getattr(self.enlace, "isoterma", None)
        if iso is None or iso is self._isoterma_vista or self.al_isoterma is None:
            return
        self._isoterma_vista = iso
        try:
            self.al_isoterma(iso)
        except Exception as ex:                                  # noqa: BLE001 — nunca frena las tramas
            self.estado["ultimo_error_isoterma"] = f"{type(ex).__name__}: {ex}"

    def enviar_borde(self) -> None:
        """La pantalla del gateway es solo «lo último»: no se encola; si falla, se manda la siguiente."""
        b = self.borde
        if b is None or self.enlace is None or not hasattr(self.enlace, "enviar_borde") or b.get("t") == self._borde_enviado_t:
            return
        try:
            self.enlace.enviar_borde(self.gateway, b)
            self._borde_enviado_t = b.get("t")
        except Exception as ex:                                  # noqa: BLE001 — nunca frena las tramas
            self.estado["ultimo_error_borde"] = f"{type(ex).__name__}: {ex}"

    def ciclo(self) -> bool:
        """Un intento de entrega. True si la cola quedó vacía."""
        regs, fin = self.cola.pendientes(self.lote)
        if not regs:
            return True
        self.enlace.enviar(self.gateway, regs)              # lanza si no llegó: el cursor no avanza
        self.cola.confirmar(fin)
        self.estado["entregados"] += len(regs)
        self.estado["ultimo_ok"] = time.time()
        return False

    def run(self):
        espera = self.espera
        while not self._parar.is_set():
            if self.enlace is None:
                self._parar.wait(self.espera)
                continue
            try:
                vacia = self.ciclo()
                espera = self.espera
                self.enviar_borde()
                self.entregar_bajada()
                if not vacia:
                    continue                                # hay más: sigue de inmediato
            except Exception as ex:                          # sin enlace o central caída: se reintenta
                self.estado["ultimo_error"] = f"{type(ex).__name__}: {ex}"
                espera = min(espera * 2, self.espera_max)
            self._parar.wait(espera)

    def detener(self):
        self._parar.set()
