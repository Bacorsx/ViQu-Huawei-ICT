"""Perfiles de sitio («regiones») del modelo de borde: un mismo modelo para la quebrada real y para cada maqueta.

El modelo de borde (central/modelo_borde.py) se entrena UNA vez, en las unidades de la quebrada piloto (cm, mm y
minutos de Santa Gracia: el perfil base). Cada sitio donde corre tiene un PERFIL que dice cómo pasar sus medidas a
esas unidades y de vuelta:

    variable del modelo = medida del sitio / escala          (nivel, subidas y lluvia)
    ventana del modelo  = ventana del sitio / escala_tiempo  (15 min de la quebrada = 30 s en la maqueta)

y una CALIBRACIÓN propia (datos/modelos/borde/calibraciones/<id>.json, herramientas/calibrar_perfil.py): una recta por
horizonte sobre el Δnivel pronosticado y el umbral de rojo del sitio, ajustados con sesiones de ese sitio (simuladas
con simulacion/maqueta.py o grabadas por el gateway). Así:

  * la quebrada real sigue usando el modelo tal cual (escalas 1 y sin calibración: el mismo resultado de siempre);
  * cada maqueta (o cada región nueva) se adapta sin tocar el modelo base: recalibrar es correr la herramienta con
    sesiones de esa maqueta. Otra maqueta (otra poza, otro orificio) es otro perfil con su propia calibración.

Perfiles incluidos: «quebrada» (Santa Gracia, Coquimbo; base) y «maqueta» (docs/PROTOTIPO_Y_MAQUETA.md). Se agregan
más con un JSON en perfiles/ (raíz de ViQu-Huawei) con los mismos campos. El perfil activo es config.PERFIL
(VIQU_PERFIL); los ids de maquetas empiezan con «maqueta» para que config.py aplique la escala de la demostración.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import config as C

DIR_PERFILES = C.RAIZ / "perfiles"
DIR_CALIBRACIONES = C.HUAWEI["modelo_borde_dir"] / "calibraciones"


@dataclass
class Perfil:
    id: str
    nombre: str
    tipo: str                         # "quebrada" | "maqueta"
    region: str                       # agrupación territorial o «laboratorio»
    escala_tiempo: float = 1.0        # segundos del sitio por segundo de la quebrada base
    escala_nivel: float = 1.0         # cm del sitio por cm de la quebrada base
    escala_lluvia: float = 1.0        # mm del sitio por mm de la quebrada base
    umbral_rojo_cm: float | None = None   # rojo del sitio (si no, el de la base × escala_nivel)
    descripcion: str = ""
    geometria: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ conversiones
    def segundos_sitio(self, minutos_base: float) -> float:
        return minutos_base * 60.0 * self.escala_tiempo

    def etiqueta_horizonte(self, minutos_base: int) -> str:
        """«30 min» en la quebrada; «60 s (≈ 30 min)» en la maqueta."""
        if abs(self.escala_tiempo - 1.0) < 1e-9:
            return f"{minutos_base} min"
        s = self.segundos_sitio(minutos_base)
        txt = f"{s:.0f} s" if s < 120 else f"{s / 60:.0f} min"
        return f"{txt} (≈ {minutos_base} min)"

    @property
    def es_base(self) -> bool:
        return self.escala_tiempo == 1.0 and self.escala_nivel == 1.0 and self.escala_lluvia == 1.0

    def rojo_cm(self) -> float:
        return float(self.umbral_rojo_cm if self.umbral_rojo_cm is not None
                     else BASE_ROJO_CM * self.escala_nivel)

    def a_dict(self) -> dict:
        return asdict(self)


# Unidades del modelo base: la quebrada piloto con los umbrales originales (no los del perfil maqueta de config).
BASE_ROJO_CM = 80.0
BASE_AMARILLO_CM = 40.0

INCLUIDOS = {
    "quebrada": Perfil(
        id="quebrada", nombre="Quebrada Santa Gracia (piloto)", tipo="quebrada", region="coquimbo",
        umbral_rojo_cm=BASE_ROJO_CM,
        descripcion="Perfil base: el modelo se entrena en estas unidades (cm, mm y minutos reales de la quebrada)."),
    "maqueta": Perfil(
        id="maqueta", nombre="Maqueta de demostración (poza D-201)", tipo="maqueta", region="laboratorio",
        # 15 min de la quebrada = 30 s de la maqueta (config: VENTANA_SUBIDA_S = 30 con el perfil maqueta)
        escala_tiempo=30.0 / 900.0,
        # rojo de la maqueta 12 cm ↔ 80 cm de la quebrada
        escala_nivel=12.0 / BASE_ROJO_CM,
        # nebulizadores: ≈ 1 mm en 2 min sobre el pluviómetro ≈ 10 mm en 1 h de tormenta en la quebrada
        escala_lluvia=0.1,
        umbral_rojo_cm=12.0,
        descripcion="Canal de 120 cm y poza de 30 × 20 × 30 cm con orificio de 23 mm (docs/PROTOTIPO_Y_MAQUETA.md).",
        geometria={"area_poza_m2": 0.30 * 0.20, "orificio_mm": 23.0, "cd": 0.6, "rebalse_cm": 25.0,
                   "caudal_bomba_max_l_s": 0.42, "altura_radar_cm": 45.0}),
}


def disponibles() -> dict[str, Perfil]:
    """Perfiles incluidos + los JSON de perfiles/ (un archivo por sitio; el campo id manda)."""
    out = dict(INCLUIDOS)
    if DIR_PERFILES.exists():
        for f in sorted(DIR_PERFILES.glob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                out[d["id"]] = Perfil(**{k: v for k, v in d.items() if k in Perfil.__dataclass_fields__})
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return out


def obtener(pid: str | None = None) -> Perfil:
    """Perfil por id; sin id, el activo (config.PERFIL). Un id desconocido de maqueta usa la maqueta incluida."""
    pid = pid or C.PERFIL
    todos = disponibles()
    if pid in todos:
        return todos[pid]
    return todos["maqueta"] if pid.startswith("maqueta") else todos["quebrada"]


activo = obtener


# ---------------------------------------------------------------------- calibración por perfil
def ruta_calibracion(pid: str) -> Path:
    return DIR_CALIBRACIONES / f"{pid}.json"


def calibracion(pid: str, incluso_no_adoptada: bool = False) -> dict | None:
    """{"horizontes": {"15": {"a", "b", "umbral_cm"}, ...}, "validacion", "fuente", ...} o None (sin calibrar).
    Una calibración que no mejoró en las sesiones de selección («adoptada»: false) no se usa al pronosticar: el
    perfil queda solo con su cambio de escala. incluso_no_adoptada=True la devuelve igual (para mostrarla)."""
    try:
        d = json.loads(ruta_calibracion(pid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if incluso_no_adoptada or d.get("adoptada", True) else None


def limpiar(o):
    """NaN e infinitos → None (JSON estricto: la API no acepta NaN)."""
    if isinstance(o, dict):
        return {k: limpiar(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [limpiar(v) for v in o]
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):         # escalares de numpy
        return limpiar(o.item())
    return o


def guardar_calibracion(pid: str, datos: dict) -> Path:
    DIR_CALIBRACIONES.mkdir(parents=True, exist_ok=True)
    r = ruta_calibracion(pid)
    r.write_text(json.dumps(limpiar(datos), indent=2, ensure_ascii=False), encoding="utf-8")
    return r


def resumen() -> list[dict]:
    """Para la API: cada perfil con sus escalas y si tiene calibración."""
    out = []
    for p in disponibles().values():
        cal = calibracion(p.id, incluso_no_adoptada=True)
        out.append({**p.a_dict(), "rojo_cm": p.rojo_cm(), "activo": p.id == obtener().id,
                    "calibrado": bool(cal and cal.get("adoptada", True)), "calibracion": cal})
    return limpiar(out)
