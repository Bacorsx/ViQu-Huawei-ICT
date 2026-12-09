"""Pronóstico en el gateway con el modelo de borde (central/modelo_borde.py), en Ascend o en CPU.

Backends, en este orden con config.HUAWEI["backend_borde"] = "auto":
  1. «ascend»: MindSpore Lite con borde.mindir en la NPU Ascend (Orange Pi AIpro con Ascend 310B, Atlas 200I DK A2);
  2. «cpu-mslite»: MindSpore Lite con borde.mindir en la CPU;
  3. «mindspore-*»: MindSpore completo con el grafo MindIR (la guía de la Orange Pi instala MindSpore + CANN);
  4. «numpy»: borde.npz con comun/mlp_numpy.py (cualquier equipo; también verifica que Ascend dé lo mismo).

Perfiles de sitio (comun/perfiles.py): el modelo está en las unidades de la quebrada piloto. En otro sitio (la
maqueta, otra región) las variables se pasan a esas unidades con las escalas del perfil (tiempo, nivel y lluvia), el
Δnivel pronosticado vuelve a las unidades del sitio y se corrige con la calibración del perfil (una recta por
horizonte y su umbral de rojo). En la quebrada (perfil base, sin calibración) el resultado es el de siempre.

Las variables se calculan con el estado de la capa crítica (niveles filtrados por Kalman, lluvia de 48 h, vibración y
el sensor aguas arriba), igual que central.modelo.preparar lo hace con la serie de 5 min. El resultado se agrega a cada
lectura (res["pronostico"]) y alimenta la vigilancia de pérdida de señal. El pronóstico nunca cambia el semáforo por sí
solo: el semáforo lo deciden las reglas deterministas (capa crítica).
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timezone

import numpy as np

import config as C
from comun import perfiles as PF
from comun.mlp_numpy import MLP

HORIZONTE_ACCION_MAX = 60      # «rojo pronosticado» para la vigilancia: solo 15–60 min (120 min es tendencia)
HORIZONTE_EXPLICADO = 30       # sin rojo previsto, se explica el pronóstico a 30 min
TOLERANCIA_LAG_S = 420.0       # tolerancia para «el nivel de hace m minutos» (en segundos de la quebrada base)
# grupos de variables para la explicación (los mismos «jugadores» que SHAP en central/modelo.py, sin humedad ni hora)
GRUPOS_BORDE = {
    "Nivel actual": ["nivel_cm"], "Nivel hace 15–60 min": ["nivel_lag15", "nivel_lag30", "nivel_lag60"],
    "Subida 15–30 min": ["subida_15min_cm", "subida_30min_cm"],
    "Lluvia 15 min–1 h": ["lluvia_15m_mm", "lluvia_30m_mm", "lluvia_1h_mm"], "Lluvia 3–6 h": ["lluvia_3h_mm", "lluvia_6h_mm"],
    "Lluvia antecedente (24–72 h)": ["lluvia_24h_mm", "lluvia_72h_mm"],
    "Umbral regional de lluvia": ["lluvia_ant1d_mm", "prob_flujo_regional"], "Vibración del suelo": ["vib_nivel"],
    "Sensor aguas arriba": ["arriba_nivel_cm", "arriba_subida_15min_cm", "arriba_vib_nivel", "tiene_arriba"],
}
# ventanas de lluvia del modelo, en segundos de la quebrada base: (nombre, desde, hasta)
VENTANAS_LLUVIA = (("lluvia_15m_mm", 900, 0), ("lluvia_30m_mm", 1800, 0), ("lluvia_1h_mm", 3600, 0),
                   ("lluvia_3h_mm", 3 * 3600, 0), ("lluvia_6h_mm", 6 * 3600, 0), ("lluvia_24h_mm", 86400, 0),
                   ("lluvia_72h_mm", 172800, 0),     # la capa crítica guarda 48 h: cota inferior de 72 h
                   ("lluvia_ant1d_mm", 172800, 86400))


def _nivel_hace(niveles, t: float, segundos: float, tolerancia_s: float):
    """Nivel filtrado de hace `segundos` (la lectura más cercana dentro de la tolerancia), o None."""
    objetivo = t - segundos
    mejor = min(niveles, key=lambda p: abs(p[0] - objetivo), default=None)
    return mejor[1] if mejor is not None and abs(mejor[0] - objetivo) <= tolerancia_s else None


def _lluvia(lluvias, t: float, desde_s: float, hasta_s: float = 0.0) -> float:
    return float(sum(mm for (tt, mm) in lluvias if hasta_s <= t - tt < desde_s))


def _aguas_arriba(nodos: dict, nid: int):
    n = nodos.get(nid, {})
    previos = [k for k, v in nodos.items() if v.get("rol") == "sensor" and v.get("quebrada") == n.get("quebrada")
               and v.get("orden", 0) < n.get("orden", 0)]
    return max(previos, key=lambda k: nodos[k]["orden"]) if previos else None


def variables_estado(niveles, lluvias, t: float, perfil: PF.Perfil | None = None, subida_15min: float | None = None,
                     vib_nivel: float = 0.0, arriba: dict | None = None) -> dict | None:
    """Variables del modelo (central.modelo_borde.FEATURES_BORDE) EN UNIDADES DE LA QUEBRADA BASE, a partir de lo
    que mide el sitio: niveles [(t, cm)] y lluvias [(t, mm)] del sitio. None si falta historia (≈ 60 min base).
    arriba: {"nivel_cm", "subida_15min", "vib_nivel"} del sensor aguas arriba (unidades del sitio) o None."""
    p = perfil or PF.obtener()
    et, en, el = p.escala_tiempo, p.escala_nivel, p.escala_lluvia
    if not niveles:
        return None
    nivel = niveles[-1][1]
    if nivel is None or (isinstance(nivel, float) and math.isnan(nivel)):
        return None
    tol = TOLERANCIA_LAG_S * et
    lag = {m: _nivel_hace(niveles, t, m * 60 * et, tol) for m in (15, 30, 60)}
    if lag[60] is None:
        return None
    l15 = lag[15] if lag[15] is not None else nivel
    l30 = lag[30] if lag[30] is not None else nivel
    sub15 = subida_15min if subida_15min is not None else nivel - l15
    x = {"nivel_cm": nivel / en, "nivel_lag15": l15 / en, "nivel_lag30": l30 / en, "nivel_lag60": lag[60] / en,
         "subida_15min_cm": (sub15 or 0.0) / en, "subida_30min_cm": (nivel - l30) / en}
    for nombre, desde, hasta in VENTANAS_LLUVIA:
        x[nombre] = _lluvia(lluvias, t, desde * et, hasta * et) / el
    x["prob_flujo_regional"] = float(C.prob_flujo_regional(x["lluvia_24h_mm"], x["lluvia_ant1d_mm"]))
    x["vib_nivel"] = float(vib_nivel or 0)
    x.update(arriba_nivel_cm=0.0, arriba_subida_15min_cm=0.0, arriba_vib_nivel=0.0, tiene_arriba=0.0)
    if arriba:
        x.update(arriba_nivel_cm=(arriba.get("nivel_cm") or 0.0) / en,
                 arriba_subida_15min_cm=(arriba.get("subida_15min") or 0.0) / en,
                 arriba_vib_nivel=float(arriba.get("vib_nivel", 0) or 0), tiene_arriba=1.0)
    x["_nivel_sitio"] = float(nivel)
    return x


def variables(capa, nid: int, t: float, perfil: PF.Perfil | None = None) -> dict | None:
    """Variables de borde para un sensor de la capa crítica (unidades de la quebrada base)."""
    st = capa.sensores.get(nid)
    if st is None or not st.niveles:
        return None
    u = st.ultimo or {}
    ar = None
    k = _aguas_arriba(capa.nodos, nid)
    sa = capa.sensores.get(k) if k is not None else None
    if sa is not None and sa.ultimo:
        ar = {"nivel_cm": sa.ultimo.get("nivel_kf"), "subida_15min": sa.ultimo.get("subida_15min"),
              "vib_nivel": sa.ultimo.get("vib_nivel", 0)}
    return variables_estado(st.niveles, st.lluvias, t, perfil, u.get("subida_15min"), u.get("vib_nivel", 0), ar)


class Pronosticador:
    """callable(capa, nid, t) -> dict, para CapaCritica(pronosticador=...). Trabaja en las unidades del perfil."""

    def __init__(self, mlp: MLP, backend: str = "numpy", modelo_lite=None, explicaciones: bool = True, modelo_ms=None,
                 perfil: PF.Perfil | None = None, calibracion: dict | None = None):
        self.mlp, self.backend, self.lite, self.modelo_ms = mlp, backend, modelo_lite, modelo_ms
        self.explicaciones = explicaciones
        self.perfil = perfil or PF.obtener()
        self.calibracion = calibracion if calibracion is not None else PF.calibracion(self.perfil.id)

    # ------------------------------------------------------------------ modelo y conversión al sitio
    def _delta(self, x: np.ndarray) -> np.ndarray:
        if self.modelo_ms is not None:
            import mindspore as ms                          # noqa: PLC0415
            return self.modelo_ms(ms.Tensor(self.mlp.normalizar(x).astype(np.float32))).asnumpy()[0]
        if self.lite is None:
            return self.mlp.predecir(x)[0]
        entradas = self.lite.get_inputs()
        entradas[0].set_data_from_numpy(self.mlp.normalizar(x).astype(np.float32))
        return self.lite.predict(entradas)[0].get_data_to_numpy()[0]

    def _recta(self, h: int) -> tuple[float, float]:
        c = (self.calibracion or {}).get("horizontes", {}).get(str(h))
        return (float(c.get("a", 1.0)), float(c.get("b", 0.0))) if c else (1.0, 0.0)

    def umbral_sitio(self, h: int) -> float:
        c = (self.calibracion or {}).get("horizontes", {}).get(str(h))
        if c and c.get("umbral_cm") is not None:
            return float(c["umbral_cm"])
        return float(self.mlp.umbrales_cm.get(h, PF.BASE_ROJO_CM)) * self.perfil.escala_nivel

    def ajuste_residual(self, v: dict | None, h: int) -> float:
        """Parte de la calibración que no pasa por el modelo base: Σ c_j·x_j sobre algunas variables (cm del sitio).
        La aprende herramientas/calibrar_perfil.py con sesiones del sitio («reentrenar con cada maqueta»)."""
        c = (self.calibracion or {}).get("horizontes", {}).get(str(h), {}).get("residual")
        if not c or v is None:
            return 0.0
        return float(sum(k * float(v.get(n, 0.0)) for n, k in zip(c["variables"], c["coef"])))

    def delta_sitio(self, d_base: float, h: int, v: dict | None = None) -> float:
        """Δnivel del modelo (cm base) → Δnivel del sitio, corregido por la calibración del perfil."""
        a, b = self._recta(h)
        return a * d_base * self.perfil.escala_nivel + b + self.ajuste_residual(v, h)

    def pronosticar_x(self, v: dict) -> dict:
        """Pronóstico desde las variables ya calculadas (variables_estado)."""
        x = np.array([[v[f] for f in self.mlp.features]], np.float32)
        t0 = time.perf_counter()
        delta = self._delta(x)
        ms = (time.perf_counter() - t0) * 1000
        nivel = float(v["_nivel_sitio"])
        horizontes = []
        for h, d in zip(self.mlp.horizontes, delta):
            pred = max(nivel + self.delta_sitio(float(d), h, v), 0.0)
            u = self.umbral_sitio(h)
            horizontes.append({"horizonte_min": h, "etiqueta": self.perfil.etiqueta_horizonte(h),
                               "segundos_sitio": round(self.perfil.segundos_sitio(h), 1),
                               "nivel_pred_cm": round(pred, 1 if self.perfil.es_base else 2),
                               "umbral_cm": round(u, 2), "rojo": bool(pred >= u), "tendencia": h > HORIZONTE_ACCION_MAX})
        accion = [x_ for x_ in horizontes if not x_["tendencia"] and x_["rojo"]]
        h_exp = accion[0]["horizonte_min"] if accion else HORIZONTE_EXPLICADO
        return {"rojo": bool(accion), "horizonte_min": accion[0]["horizonte_min"] if accion else None,
                "etiqueta": accion[0]["etiqueta"] if accion else None,
                "horizontes": horizontes, "backend": self.backend, "ms": round(ms, 3),
                "perfil": self.perfil.id, "calibrado": self.calibracion is not None,
                "explicacion": self.explicar(x, nivel, h_exp, v) if self.explicaciones else None}

    def __call__(self, capa, nid: int, t: float) -> dict | None:
        v = variables(capa, nid, t, self.perfil)
        if v is None:
            return None
        out = self.pronosticar_x(v)
        out["hora"] = datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")
        return out

    def explicar(self, x: np.ndarray, nivel: float, horizonte: int, v: dict | None = None) -> dict | None:
        """Explicación en el borde: gradientes integrados del mismo perceptrón (numpy, CPU del gateway), agrupados
        como los «jugadores» de SHAP de la central. Dice cuántos cm (del sitio) de la subida prevista aporta cada grupo.
        Si el perfil tiene ajuste residual, aparece como un grupo más («ajuste del perfil»): la suma sigue cerrando."""
        if horizonte not in self.mlp.horizontes:
            return None
        t0 = time.perf_counter()
        j = self.mlp.horizontes.index(horizonte)
        a_cal, _ = self._recta(horizonte)
        k = a_cal * self.perfil.escala_nivel                   # cm del modelo → cm del sitio (aporte lineal)
        a = self.mlp.atribuciones(x, j) * k
        por_grupo = {g: float(sum(a[self.mlp.features.index(c)] for c in cols if c in self.mlp.features))
                     for g, cols in GRUPOS_BORDE.items()}
        resid = self.ajuste_residual(v, horizonte)
        if resid:
            por_grupo[f"Ajuste del perfil «{self.perfil.id}»"] = resid
        base_modelo = float(self.mlp.capas(np.zeros((1, len(self.mlp.features)), np.float32))[0, j])
        base = self.delta_sitio(base_modelo, horizonte)
        tot = sum(abs(v) for v in por_grupo.values()) or 1.0
        top = sorted(por_grupo.items(), key=lambda kv: -abs(kv[1]))[:3]
        pred = max(nivel + base + sum(por_grupo.values()), 0.0)
        fmt = ".0f" if self.perfil.es_base else ".1f"
        texto = (f"A {self.perfil.etiqueta_horizonte(horizonte)} se prevén {pred:{fmt}} cm (ahora {nivel:{fmt}} cm): "
                 + "; ".join(f"{g.lower()} {'+' if v >= 0 else '−'}{abs(v):.1f} cm ({100 * abs(v) / tot:.0f} %)"
                             for g, v in top) + ".")
        return {"horizonte_min": horizonte, "base_cm": round(base, 2),
                "aportes_cm": {g: round(v, 2) for g, v in por_grupo.items()}, "texto": texto,
                "metodo": "gradientes integrados (32 pasos) sobre el modelo de borde",
                "ms": round((time.perf_counter() - t0) * 1000, 3)}


def _mslite(ruta, objetivo: str):
    import mindspore_lite as mslite                    # noqa: PLC0415 — solo en el gateway con MindSpore Lite
    ctx = mslite.Context()
    ctx.target = [objetivo]
    if objetivo == "ascend":
        ctx.ascend.device_id = 0
    m = mslite.Model()
    m.build_from_file(str(ruta), mslite.ModelType.MINDIR, ctx)
    return m


def cargar_pronosticador(backend: str | None = None, perfil: str | PF.Perfil | None = None) -> Pronosticador | None:
    """El mejor backend disponible, o None si no hay modelo de borde exportado (el gateway sigue sin pronóstico).
    perfil: id o Perfil (por omisión el activo, config.PERFIL), con su calibración si la tiene."""
    d = C.HUAWEI["modelo_borde_dir"]
    npz = d / "borde.npz"
    if not npz.exists():
        return None
    mlp = MLP.cargar(npz)
    pf = perfil if isinstance(perfil, PF.Perfil) else PF.obtener(perfil)
    pedido = backend or C.HUAWEI["backend_borde"]
    mindir = d / "borde.mindir"
    if pedido in ("auto", "ascend", "cpu-mslite") and mindir.exists():
        for objetivo, nombre in (("ascend", "ascend"), ("cpu", "cpu-mslite")):
            if pedido not in ("auto", nombre):
                continue
            try:
                return Pronosticador(mlp, nombre, _mslite(mindir, objetivo), perfil=pf)
            except Exception:                                          # noqa: BLE001 — sin NPU o sin MindSpore Lite
                continue
    # MindSpore completo (la guía oficial de la Orange Pi AIpro instala MindSpore + CANN, no siempre MindSpore Lite)
    if pedido in ("auto", "ascend", "mindspore-ascend", "mindspore-cpu") and mindir.exists():
        for objetivo in (("Ascend", "CPU") if pedido == "auto" else
                         ("Ascend",) if pedido in ("ascend", "mindspore-ascend") else ("CPU",)):
            try:
                return Pronosticador(mlp, f"mindspore-{objetivo.lower()}", modelo_ms=_mindspore(mindir, objetivo),
                                     perfil=pf)
            except Exception:                                          # noqa: BLE001 — sin MindSpore o sin NPU
                continue
    return Pronosticador(mlp, "numpy", perfil=pf)


def _mindspore(ruta, dispositivo: str):
    import mindspore as ms                              # noqa: PLC0415 — solo donde está instalado MindSpore
    from mindspore import nn
    ms.set_device(dispositivo) if hasattr(ms, "set_device") else ms.set_context(device_target=dispositivo)
    if ms.get_context("device_target") != dispositivo:
        raise RuntimeError(f"MindSpore no tiene {dispositivo}")
    return nn.GraphCell(ms.load(str(ruta)))
