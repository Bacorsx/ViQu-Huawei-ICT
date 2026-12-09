"""Control de acceso a la información de ViQu desde fuera de este equipo.

Principio: el servidor escucha SOLO en 127.0.0.1 (lanzador/servicio.py). Lo que llega «de afuera» entra por un túnel
saliente (cloudflared, que reenvía desde 127.0.0.1 y agrega `CF-Connecting-IP`) o por el proxy de la nube
(`X-Forwarded-For`). Nunca se abre un puerto de entrada.

Este módulo:
  * decide si una solicitud es LOCAL (este equipo) o REMOTA;
  * exige sesión en el visualizador para toda solicitud remota (salvo la portada, el contexto y el ingreso);
  * cierra a lo remoto la documentación interactiva, la recepción de los gateways y el control de la simulación;
  * limita la frecuencia (por clave de API y por IP) y bloquea el ingreso tras 5 intentos fallidos;
  * agrega cabeceras de seguridad (CSP, anti-iframe, sin «sniffing», HSTS bajo HTTPS);
  * deja un registro de accesos encadenado con HMAC (datos/accesos.jsonl), que el Analista revisa.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import Request
from fastapi.responses import JSONResponse

import config as C
from comun import auditoria

LOCALES = {"127.0.0.1", "::1", "localhost", "testclient"}
ACCESOS = C.DATOS / "accesos.jsonl"
# rutas del visualizador que se pueden pedir sin sesión aunque la solicitud sea remota
PUBLICAS_V1 = {"/api/v1/contexto", "/api/v1/sesion"}
# nunca desde afuera: documentación interactiva, recepción de gateways, control del equipo
SOLO_LOCAL = ("/docs", "/redoc", "/openapi.json", "/central/", "/api/v1/sistema")
# cabeceras que pone un proxy o un túnel: con ellas la conexión no viene directo del gateway
REENVIO = ("x-forwarded-for", "x-forwarded-proto", "forwarded", "cf-connecting-ip")
CSP = ("default-src 'self'; img-src 'self' data: blob: https://services.arcgisonline.com "
       "https://s3.amazonaws.com; connect-src 'self' https://s3.amazonaws.com https://services.arcgisonline.com; "
       "worker-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; font-src 'self' data:; "
       "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


def ip_real(req: Request) -> str:
    """IP de quien consulta. Solo se cree en las cabeceras del túnel o del proxy si la conexión llega desde este
    mismo equipo (el túnel corre aquí); si no, cualquiera podría falsificarlas."""
    directa = req.client.host if req.client else "?"
    if directa in LOCALES:
        cf = req.headers.get("cf-connecting-ip")
        if cf:
            return cf.strip()
        xff = req.headers.get("x-forwarded-for")
        if xff:
            return xff.split(",")[0].strip()
    return directa


def es_local(req: Request) -> bool:
    """Local = la conexión nace en este equipo y no viene reenviada por el túnel ni por un proxy."""
    directa = req.client.host if req.client else "?"
    return directa in LOCALES and not any(req.headers.get(h) for h in REENVIO)


# ------------------------------------------------------------------------------------------------- límites
class Limite:
    """Ventana deslizante en memoria: como mucho `n` solicitudes por `ventana_s` por clave."""

    def __init__(self):
        self._t: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def permitir(self, clave: str, n: int, ventana_s: float = 60) -> bool:
        ahora = time.monotonic()
        with self._lock:
            q = self._t[clave]
            while q and ahora - q[0] > ventana_s:
                q.popleft()
            if len(q) >= n:
                return False
            q.append(ahora)
            return True

    def limpiar(self):
        with self._lock:
            self._t.clear()


LIMITE = Limite()


class Bloqueo:
    """Tras 5 ingresos fallidos (por usuario o por IP) se bloquea 15 minutos."""
    MAX, BLOQUEO_S = 5, 900

    def __init__(self):
        self._f: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def bloqueado(self, *claves: str) -> bool:
        ahora = time.time()
        with self._lock:
            return any(len([t for t in self._f[k] if ahora - t < self.BLOQUEO_S]) >= self.MAX for k in claves)

    def fallo(self, *claves: str):
        with self._lock:
            for k in claves:
                self._f[k].append(time.time())

    def exito(self, *claves: str):
        with self._lock:
            for k in claves:
                self._f.pop(k, None)


BLOQUEO = Bloqueo()


# ------------------------------------------------------------------------------------------------- registro
_clave_accesos = None
_registro = None
_reg_lock = threading.Lock()


def _reg():
    global _clave_accesos, _registro
    with _reg_lock:
        if _registro is None or _registro.ruta != ACCESOS:
            _clave_accesos = hmac.new(bytes.fromhex(C.CLAVE_MAESTRA_HEX), b"viqu-accesos", hashlib.sha256).digest()
            _registro = auditoria.RegistroFirmado(ACCESOS, _clave_accesos)
        return _registro


def anotar(req: Request, estado: int, quien: str | None = None, motivo: str = ""):
    try:
        _reg().agregar({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ip": ip_real(req),
                        "local": es_local(req), "metodo": req.method, "ruta": req.url.path[:200],
                        "estado": int(estado), "quien": quien or "—", "motivo": motivo[:200]})
    except Exception:                                              # noqa: BLE001 — el registro nunca tumba la API
        pass


def leer_accesos(limite: int = 300) -> dict:
    try:
        lineas = ACCESOS.read_text(encoding="utf-8").splitlines()[-int(limite):]
        filas = [json.loads(x) for x in lineas if x.strip()]
    except OSError:
        filas = []
    ver = auditoria.verificar(ACCESOS, _reg() and _clave_accesos) if ACCESOS.exists() else {"ok": True}
    return {"integro": bool(ver.get("ok")), "filas": [{k: f.get(k) for k in ("ts", "ip", "local", "metodo", "ruta",
                                                                             "estado", "quien", "motivo")}
                                                      for f in reversed(filas)]}


# ------------------------------------------------------------------------------------------------- middleware
def cabeceras(resp, req: Request):
    h = resp.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "no-referrer")
    h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    h.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if not req.url.path.startswith(("/api/datos/docs", "/docs", "/redoc")):
        h.setdefault("Content-Security-Policy", CSP)
    if req.headers.get("x-forwarded-proto") == "https" or req.url.scheme == "https":
        h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return resp


def _denegar(req: Request, codigo: int, detalle: str, quien: str | None = None):
    anotar(req, codigo, quien, detalle)
    return cabeceras(JSONResponse({"detail": detalle}, status_code=codigo), req)


async def middleware(req: Request, siguiente):
    ruta = req.url.path
    local = es_local(req)
    quien = None
    if not local:
        # la recepción de los gateways solo entra por la instancia HTTPS con mTLS (central/api.py, puerto 8443 con
        # --ssl-cert-reqs 2: sin certificado de gateway la conexión TLS ni siquiera se establece). Lo reenviado por un
        # proxy (nginx agrega X-Forwarded-*) NUNCA cuenta como mTLS: el HTTPS lo terminó el proxy, sin certificado.
        reenviada = any(req.headers.get(h) for h in REENVIO)
        mtls = ruta.startswith("/central/") and req.url.scheme == "https" and not reenviada
        if ruta.startswith(SOLO_LOCAL) and not mtls:
            return _denegar(req, 403, "Solo disponible en el equipo del servidor")
        if ruta.startswith("/api/v1/") and ruta not in PUBLICAS_V1:
            from central import api_v1
            auth = req.headers.get("authorization", "")
            ses = api_v1._leer_token(auth[7:]) if auth.startswith("Bearer ") else None
            if ses is None:
                return _denegar(req, 401, "Inicia sesión para consultar ViQu desde fuera del equipo")
            quien = f"{ses.get('nombre')} ({ses.get('rol')})"
        if not LIMITE.permitir(f"ip:{ip_real(req)}", 600):
            return _denegar(req, 429, "Demasiadas consultas: espera un minuto", quien)
    resp = await siguiente(req)
    if not local and not ruta.startswith("/assets/") or req.method != "GET" or ruta.startswith("/api/datos/"):
        if ruta != "/api/v1/stream" or resp.status_code != 200:
            anotar(req, resp.status_code, quien)
    return cabeceras(resp, req)


def origenes_cors() -> list[str]:
    """Orígenes de navegador autorizados a consumir la API pública (credenciales.json → publicacion.origenes)."""
    try:
        d = json.loads((C.RAIZ / "credenciales.json").read_text(encoding="utf-8-sig"))
        return [o for o in d.get("publicacion", {}).get("origenes", []) if isinstance(o, str) and o.startswith("https://")]
    except (OSError, ValueError):
        return []
