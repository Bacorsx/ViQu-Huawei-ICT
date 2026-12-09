"""Iniciador de ViQu: ventana nativa (pywebview + WebView2) con la MISMA estética del visualizador.

  python -m lanzador.iniciador            # o doble clic en «Abrir ViQu.exe»
  python -m lanzador.iniciador --navegador  # sin ventana nativa: abre el iniciador en Edge/Chrome como app

Qué hace:
  1. Levanta (o reutiliza) el servidor Medallón como SERVICIO del equipo (lanzador/servicio.py, solo 127.0.0.1).
     Ese servidor sirve la API /api/v1, la API pública de datos y el visualizador compilado (frontend/dist).
  2. Abre la ventana del iniciador (ruta #/iniciador del visualizador). La pantalla llama a esta clase `Api` por el
     puente de pywebview (window.pywebview.api): revisar el equipo, preparar la base, iniciar/detener la
     simulación, cortar el enlace 4G para ver el respaldo Iridium y abrir cada vista por rol en su propia ventana.
  3. Cerrar el iniciador NO apaga ViQu: el servidor y la simulación siguen para los visualizadores abiertos (en
     ventanas o en el navegador). Para apagar todo está el botón «Apagar ViQu» (o `python -m lanzador.servicio
     detener`).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from collections import deque
from pathlib import Path
from urllib.parse import quote

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)

import config as C  # noqa: E402

TITULO = "ViQu · Iniciador"
ROLES = {"jefatura": "Jefatura", "cogrid": "COGRID", "cientifico": "Científico", "analista": "Analista",
         "tesista": "Tesista", "demo": "Feria"}


class Servidor:
    """Adaptador al servicio desacoplado (lanzador/servicio.py)."""

    def __init__(self, registro):
        self.registro = registro

    @property
    def url(self) -> str | None:
        from lanzador import servicio
        return servicio.estado()["url"]

    @property
    def pid(self) -> int | None:
        from lanzador import servicio
        return servicio.estado()["pid"]

    def vivo(self) -> bool:
        from lanzador import servicio
        return servicio.estado()["vivo"]

    def iniciar(self) -> str:
        from lanzador import servicio
        ya = servicio.estado()["vivo"]
        e = servicio.iniciar()
        self.registro(("Servidor Medallón ya en marcha en " if ya else "Servidor Medallón en ") + e["url"])
        return e["url"]

    def detener(self):
        from lanzador import servicio
        servicio.detener()


class Api:
    """Lo que la pantalla del iniciador puede pedir (window.pywebview.api.<método>). Todo devuelve JSON simple."""

    def __init__(self):
        self._log: deque[dict] = deque(maxlen=400)
        self.servidor = Servidor(self._anotar)
        self._ocupado: str | None = None
        self._ventanas: dict[str, object] = {}

    # --------------------------------------------------------------------------------------------- utilidades
    def _anotar(self, texto: str, nivel: str = "info"):
        self._log.append({"t": time.strftime("%H:%M:%S"), "nivel": nivel, "texto": texto})

    def _tarea(self, nombre: str, f):
        if self._ocupado:
            return {"ok": False, "error": f"Espera: {self._ocupado} en curso"}

        def correr():
            self._ocupado = nombre
            try:
                r = f()
                self._anotar(f"✓ {nombre}" + (f": {r}" if isinstance(r, str) else ""), "ok")
            except Exception as e:                                 # noqa: BLE001 — se muestra en la ventana
                self._anotar(f"✗ {nombre}: {type(e).__name__}: {e}", "error")
            finally:
                self._ocupado = None
        threading.Thread(target=correr, daemon=True).start()
        return {"ok": True}

    # --------------------------------------------------------------------------------------------- consultas
    def registro(self, desde: int = 0):
        return list(self._log)[int(desde):]

    def estado(self):
        """Resumen para las tarjetas del iniciador (rápido: se pide cada 2 s)."""
        out = {"ocupado": self._ocupado, "servidor": {"vivo": self.servidor.vivo(), "url": self.servidor.url},
               "despliegue": C.DESPLIEGUE, "trl": C.TRL, "fase": C.FASE_RED,
               "fases": {k: v["nombre"] for k, v in C.FASES.items()},
               "visualizador": (C.FRONTEND_DIST / "index.html").exists()}
        try:
            from comun import almacen
            ok = almacen.disponible()
            filas = almacen.filas("SELECT count(*) AS n, max(ts) AS ult FROM gold_serie_5min")[0] if ok else {}
            out["base"] = {"ok": ok, "url": C.DB_URL.rsplit("@", 1)[-1] if C.DB_URL else None,
                           "filas_oro": int(filas.get("n") or 0), "ultimo": str(filas.get("ult") or "")}
        except Exception as e:                                     # noqa: BLE001
            out["base"] = {"ok": False, "error": str(e)[:200]}
        try:
            m = json.loads((C.MODELOS / "metricas.json").read_text(encoding="utf-8"))
            vig = json.loads((C.MODELOS / "vigente.json").read_text(encoding="utf-8")) if (C.MODELOS / "vigente.json").exists() else {}
            out["modelo"] = {"ok": True, "version": vig.get("version") or vig.get("id") or m.get("version"),
                             "horizontes": sorted(int(k) for k in (m.get("horizontes") or {}).keys())
                             if isinstance(m.get("horizontes"), dict) else [15, 30, 60, 120]}
        except Exception as e:                                     # noqa: BLE001
            out["modelo"] = {"ok": False, "error": str(e)[:200]}
        try:
            from simulacion import control
            e = control.estado()
            t, ctl = e.get("terreno", {}), e.get("control", {})
            out["simulacion"] = {"activa": e["activa"], "sana": e["sana"], "parcial": e["parcial"],
                                 "caidos": list(e["caidos"]), "modo": t.get("modo"), "escenario": t.get("situacion_nombre"),
                                 "progreso": t.get("progreso"), "factor": t.get("factor"), "pausa": bool(ctl.get("pausa")),
                                 "sin_enlace": bool(ctl.get("sin_enlace")), "sin_satelite": bool(ctl.get("sin_satelite")),
                                 "camino": (t.get("central") or {}).get("camino"),
                                 "pendientes": (t.get("central") or {}).get("pendientes")}
        except Exception as e:                                     # noqa: BLE001
            out["simulacion"] = {"activa": False, "error": str(e)[:200]}
        return out

    def opciones(self):
        from simulacion import catastrofes, escenario
        return {"situaciones": {k: v["nombre"] for k, v in escenario.SITUACIONES.items()},
                "modos": {k: {"nombre": v[0], "texto": v[1]} for k, v in escenario.MODOS.items()},
                "catastrofes": [{"id": k, "nombre": v["nombre"], "piloto": bool(v.get("piloto"))}
                                for k, v in catastrofes.eventos().items()],
                "roles": ROLES}

    def revisar(self):
        """Revisión del equipo (lanzador/verificar.py): Python, librerías, PostgreSQL, paquete, red y puerto."""
        from lanzador import verificar
        return verificar.revisar()

    # --------------------------------------------------------------------------------------------- acciones
    def preparar(self):
        """Esquema de la base al día y equipos cargados. Si la base está vacía, carga el paquete (historia y modelo)."""
        def hacer():
            from central import carga
            from comun import almacen
            if not almacen.disponible():
                raise RuntimeError("PostgreSQL no responde. Instálalo con «Instalar ViQu-Huawei.cmd» / instalar_huawei.sh (crea la base viqu_huawei).")
            from lanzador import instalar
            pg = instalar.credenciales()
            cargo = instalar.cargar_base(pg)          # solo si la base está vacía; nunca sobrescribe
            if cargo:
                instalar.copiar_modelo_y_datos()
            carga.preparar_base()
            return "historia y modelo cargados" if cargo else "esquema al día"
        return self._tarea("Preparar la base", hacer)

    def iniciar_servidor(self):
        return self._tarea("Iniciar el servidor", self.servidor.iniciar)

    def iniciar_simulacion(self, modo: str = "escenario", situacion: str = "tormenta", factor: float = 60,
                           evento: str | None = None):
        def hacer():
            from simulacion import control
            padre = self.servidor.pid
            if not padre:
                self.servidor.iniciar()
                padre = self.servidor.pid
            r = control.iniciar(situacion=situacion, factor=float(factor), modo=modo, evento=evento or None,
                                padre=padre)
            return f"{modo} · {situacion if modo == 'escenario' else evento or 'CEAZA en vivo'} · ×{r['factor']}"
        return self._tarea("Iniciar la simulación", hacer)

    def detener_simulacion(self):
        def hacer():
            from simulacion import control
            control.detener()
            return "detenida"
        return self._tarea("Detener la simulación", hacer)

    def reanudar(self):
        def hacer():
            from simulacion import control
            return control.reanudar()
        return self._tarea("Reanudar la simulación", hacer)

    def cambiar(self, clave: str, valor):
        """Controles en vivo de la simulación: pausa, factor, sin_enlace (corta el 4G → Iridium), sin_satelite."""
        if clave not in ("pausa", "factor", "sin_enlace", "sin_satelite"):
            return {"ok": False, "error": "control desconocido"}
        from simulacion import control
        control.cambiar(**{clave: valor})
        self._anotar(f"Simulación: {clave} = {valor}")
        return {"ok": True}

    def tunel(self):
        """Estado de la publicación en Internet (túnel con nombre + Cloudflare Access): qué falta para activarla."""
        from lanzador import tunel
        return tunel.estado()

    def cambiar_fase(self, fase: str):
        def hacer():
            from simulacion import control
            control.cambiar_fase(fase)
            return f"fase {fase} (se aplica al reiniciar el servidor y la simulación)"
        return self._tarea("Cambiar la fase", hacer)

    # --------------------------------------------------------------------------------------------- usuarios
    def usuarios(self):
        """Usuarios creados (sin claves): nombre, rol y vistas que ve."""
        from comun import usuarios
        return usuarios.lista()

    def crear_usuarios(self):
        """Un usuario por rol (nombre = rol) con clave al azar. Las claves se devuelven UNA vez para mostrarlas."""
        from comun import usuarios
        hechos = usuarios.crear_todos()
        self._anotar(f"Usuarios creados: {', '.join(hechos)}" if hechos else "Ya había usuarios para todos los roles",
                     "ok")
        return {"ok": True, "claves": hechos}

    def nueva_clave(self, nombre: str):
        from comun import usuarios
        try:
            clave = usuarios.nueva_clave(nombre)
        except KeyError as e:
            return {"ok": False, "error": str(e)}
        self._anotar(f"Clave nueva para {nombre}", "ok")
        return {"ok": True, "claves": {nombre: clave}}

    def abrir(self, rol: str, navegador: bool = False):
        """Abre una ventana en la portada con el usuario del rol ya escrito: hay que poner la clave. La demo de feria
        (datos grabados, sin servidor de por medio) entra directo."""
        if not self.servidor.vivo():
            return {"ok": False, "error": "Primero inicia el servidor"}
        if rol == "demo":
            url = f"{self.servidor.url}/?demo#/demo"
        else:
            from comun import usuarios
            if not usuarios.usuarios():
                return {"ok": False, "error": "Crea los usuarios primero (tarjeta Usuarios)"}
            nombre = next((f["nombre"] for f in usuarios.lista() if f["rol"] == rol), "") if rol else ""
            url = f"{self.servidor.url}/{f'?usuario={quote(nombre)}' if nombre else ''}#/"
        if navegador:
            webbrowser.open_new(url)
        else:
            import webview
            w = webview.create_window(f"{ROLES.get(rol, rol)} · ViQu", url, width=1600, height=960, min_size=(1100, 700),
                                      background_color="#070b14")
            self._ventanas[rol] = w
        self._anotar(f"Abierta la vista {ROLES.get(rol, rol)}")
        return {"ok": True}

    def cerrar(self):
        """Al cerrar la ventana del iniciador no se apaga nada (los visualizadores siguen funcionando)."""
        self._anotar("Iniciador cerrado: ViQu sigue en marcha")

    def apagar(self):
        """Apaga el servidor y la simulación (botón «Apagar ViQu», con confirmación en la pantalla)."""
        def hacer():
            self.servidor.detener()
            return "servidor y simulación detenidos"
        return self._tarea("Apagar ViQu", hacer)


def _app_navegador(url: str) -> bool:
    """Abre la URL como «ventana de app» de Edge o Chrome (sin pestañas ni barra de direcciones)."""
    rutas = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
             r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/usr/bin/google-chrome", "/usr/bin/chromium",
             "/usr/bin/microsoft-edge"]
    for r in rutas:
        if Path(r).exists():
            subprocess.Popen([r, f"--app={url}", "--window-size=1280,860"])
            return True
    return webbrowser.open_new(url)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--navegador", action="store_true", help="sin ventana nativa: usa Edge/Chrome en modo app")
    a = ap.parse_args(argv)
    api = Api()
    api._anotar("ViQu · iniciador abierto")
    try:
        url = api.servidor.iniciar()
    except Exception as e:                                         # noqa: BLE001
        url = None
        api._anotar(f"✗ No se pudo iniciar el servidor: {e}", "error")
    if a.navegador or url is None:
        if url:
            _app_navegador(f"{url}/#/iniciador")
            print("Iniciador en el navegador. ViQu queda en marcha; para apagarlo: python -m lanzador.servicio detener")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                pass
            return 0
    try:
        import webview
    except ImportError:
        _app_navegador(f"{url}/#/iniciador")
        return 0
    if url:
        w = webview.create_window(TITULO, f"{url}/#/iniciador", js_api=api, width=1180, height=820,
                                  min_size=(980, 680), background_color="#070b14")
    else:
        w = webview.create_window(TITULO, html=_PAGINA_ERROR.format(log="<br>".join(x["texto"] for x in api.registro())),
                                  width=760, height=420, background_color="#070b14")
    w.events.closed += api.cerrar
    webview.start(gui="edgechromium" if os.name == "nt" else None, debug=bool(os.environ.get("VIQU_DEBUG")))
    return 0


_PAGINA_ERROR = """<html><body style="background:#070b14;color:#e6edf6;font-family:Segoe UI,sans-serif;padding:28px">
<h2 style="margin:0 0 8px">ViQu no pudo iniciar el servidor</h2>
<p style="color:#9fb0c9">Revisa que PostgreSQL esté instalado (Instalar ViQu-Huawei.cmd) y vuelve a abrir ViQu-Huawei.</p>
<pre style="background:#0d1422;border:1px solid #22304a;border-radius:8px;padding:12px;white-space:pre-wrap">{log}</pre>
</body></html>"""


if __name__ == "__main__":
    sys.exit(main())
