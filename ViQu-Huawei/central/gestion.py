"""Gestión: costos y mantención, beneficio por habitante y por activo crítico, y calculadora en vivo.

Todo el cálculo vive aquí (servidor); el visualizador solo edita la configuración y muestra el resultado.

Configuración (lo que la calculadora edita):
  bom          lista de materiales por tipo de equipo: partes con precio, vida útil, cantidad y fuente. Se pueden
               modificar o agregar partes (marcadas «agregada»).
  inventario   filas por quebrada (o grupo de quebradas «por definir»): comuna, fase, cuántas quebradas representa,
               sensores, repetidores y gateways POR quebrada, tipo de gateway y costos de instalación.
  operacion    visitas, conectividad, servidor, energía, personal, reserva por robos y daños, aluviones por año.
  fases        fases incluidas en el cálculo (1 piloto · 2 comuna · 3 aledañas · 4 región).

Resultado: gasto año a año por categoría, totales a 1/3/5/10 años y desglose por quebrada, comuna y fase. Los costos
compartidos (servidor y personal) se reparten entre quebradas según su número de sensores.
Precios cotizados con fuente en central/costos.py (dólar observado y fecha de cotización); lo «referencia (a cotizar)»
es un supuesto rotulado.
"""
from __future__ import annotations

import json
import math
import re
from copy import deepcopy
from pathlib import Path

import config as C
from central import costos as K

HORIZONTES = (1, 3, 5, 10)
CATEGORIAS = K.CATEGORIAS
EQUIPOS = {k: v[0] for k, v in K.EQUIPOS.items()}
ESCENARIOS = C.DATOS / "gestion" / "escenarios"


def bom_inicial() -> dict:
    return {k: [{"funcion": f, "componente": c, "clp": int(p), "vida_anios": int(v), "cantidad": 1, "fuente": fu,
                 "agregada": False} for f, c, p, v, fu in v_[1]] for k, v_ in K.EQUIPOS.items()}


def _beneficio_base() -> dict:
    try:
        return json.loads((C.GEO / "beneficio.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"quebradas": []}


def inventario_inicial() -> list[dict]:
    """Quebradas con geometría (geo/beneficio.json) más grupos «por definir» hasta completar las cantidades de cada
    fase de central/costos.FASES (6 quebradas en la fase 2, 18 en la 3, 45 en la 4; 12 gateways en la región)."""
    base = {q["id"]: q for q in _beneficio_base().get("quebradas", [])}
    filas = []

    def fila(id_, nombre, comuna, fase, n, gw, tipo_gw, inst=True):
        f = K.FASES[max(fase, 2) if inst else 1]
        filas.append({"id": id_, "quebrada": nombre, "comuna": comuna, "fase": fase, "quebradas": n,
                      "sensores": 2, "repetidores": 1, "gateways": gw, "tipo_gateway": tipo_gw,
                      "instalacion_sensor": f["instalacion_sensor"], "instalacion_repetidor": f["instalacion_repetidor"],
                      "instalacion_gateway": f["instalacion_gateway"], "por_definir": id_.startswith("grupo")})
    sg = base.get("santa-gracia", {})
    fila("santa-gracia", "Quebrada Santa Gracia", sg.get("comuna", "La Serena"), 1, 1, 1, "gateway_piloto", inst=False)
    for qid in ("marquesa", "de-talca", "el-arrayan"):
        q = base.get(qid)
        if q:
            fila(qid, q["nombre"], q["comuna"], 2, 1, 0, "gateway_terreno")
    n2 = K.FASES[2]["quebradas"] - 1 - sum(1 for f in filas if f["fase"] == 2)
    fila("grupo-f2", "Otras quebradas de la comuna (por definir)", "La Serena", 2, max(n2, 0),
         K.FASES[2]["gateways"] - 1, "gateway_terreno")
    fila("grupo-f3", "Comunas aledañas (por definir)", "Coquimbo · Vicuña · Andacollo", 3,
         K.FASES[3]["quebradas"] - K.FASES[2]["quebradas"], K.FASES[3]["gateways"] - K.FASES[2]["gateways"],
         "gateway_terreno")
    fila("grupo-f4", "Resto de la región (por definir)", "Región de Coquimbo", 4,
         K.FASES[4]["quebradas"] - K.FASES[3]["quebradas"], K.FASES[4]["gateways"] - K.FASES[3]["gateways"],
         "gateway_terreno")
    # en cada grupo de varias quebradas, los gateways van por grupo: se expresan por quebrada con decimales
    for f in filas:
        if f["quebradas"] > 1:
            f["gateways"] = round(f["gateways"] / f["quebradas"], 3)
    return filas


def operacion_inicial(fase_max: int = 4) -> dict:
    f = K.FASES[fase_max]
    return {k: f[k] for k in ("visitas_quebrada_anio", "costo_visita", "conectividad_mes_gateway", "servidor_mes",
                              "energia_anio_gateway", "personal_mes", "reserva_danos_pct", "aluviones_quebrada_anio")}


def config_inicial() -> dict:
    return {"bom": bom_inicial(), "inventario": inventario_inicial(), "operacion": operacion_inicial(4),
            "fases": [1, 2, 3, 4]}


def catalogo() -> dict:
    return {"config": config_inicial(), "equipos": EQUIPOS, "categorias": CATEGORIAS, "horizontes": list(HORIZONTES),
            "fases": {k: {"nombre": v["nombre"], "alcance": v["alcance"], "nota": v["nota"]} for k, v in K.FASES.items()},
            "operacion_por_fase": {k: operacion_inicial(k) for k in K.FASES},
            "cotizacion": {"fecha": K.FECHA_COTIZACION, "dolar": K.TIPO_CAMBIO, "importacion": K.IMPORTACION},
            "topes": K.topes()}


# ------------------------------------------------------------------------------------------------- cálculo
def _num(v, defecto=0.0) -> float:
    try:
        f = float(v)
        return f if math.isfinite(f) and f >= 0 else defecto
    except (TypeError, ValueError):
        return defecto


def _costo_equipo(partes: list[dict]) -> float:
    return sum(_num(p.get("clp")) * _num(p.get("cantidad"), 1) for p in partes)


def _recambio(partes: list[dict], anio: int) -> float:
    """Partes que se reponen al inicio de `anio` según su vida útil (año 1 = compra, sin recambios)."""
    tot = 0.0
    for p in partes:
        vida = int(_num(p.get("vida_anios"), 99))
        if anio > 1 and 0 < vida < 99 and (anio - 1) % vida == 0:
            tot += _num(p.get("clp")) * _num(p.get("cantidad"), 1)
    return tot


def calcular(cfg: dict, anios: int = 10) -> dict:
    bom = cfg.get("bom") or bom_inicial()
    op = {**operacion_inicial(4), **(cfg.get("operacion") or {})}
    fases = set(cfg.get("fases") or [1, 2, 3, 4])
    filas = [f for f in (cfg.get("inventario") or inventario_inicial()) if int(_num(f.get("fase"), 1)) in fases
             and _num(f.get("quebradas")) > 0]
    costo_eq = {k: _costo_equipo(v) for k, v in bom.items()}
    cable = next((_num(p.get("clp")) for p in bom.get("sensor", []) if p.get("funcion") == "Detritos"), 3000)
    total_sens = sum(_num(f["quebradas"]) * _num(f.get("sensores")) for f in filas) or 1

    anual = [{c: 0.0 for c in CATEGORIAS} | {"anio": a} for a in range(1, anios + 1)]
    por_fila = {}
    for f in filas:
        nq = _num(f["quebradas"])
        n = {"sensor": nq * _num(f.get("sensores")), "repetidor": nq * _num(f.get("repetidores")),
             f.get("tipo_gateway", "gateway_terreno"): nq * _num(f.get("gateways"))}
        n_gw = nq * _num(f.get("gateways"))
        valor = sum(costo_eq.get(e, 0) * k for e, k in n.items())
        inst = (n["sensor"] * _num(f.get("instalacion_sensor")) + n["repetidor"] * _num(f.get("instalacion_repetidor"))
                + n_gw * _num(f.get("instalacion_gateway")))
        peso = n["sensor"] / total_sens
        serie = []
        for a in range(1, anios + 1):
            rec = sum(_recambio(bom.get(e, []), a) * k for e, k in n.items())
            rec += _num(op["aluviones_quebrada_anio"]) * nq * (cable + _num(op["costo_visita"]) * 0.5)
            fila_a = {"equipos": valor if a == 1 else 0, "instalacion": inst if a == 1 else 0, "recambios": rec,
                      "mantencion": nq * _num(op["visitas_quebrada_anio"]) * _num(op["costo_visita"]),
                      "conectividad": 12 * n_gw * _num(op["conectividad_mes_gateway"]),
                      "servidor": 12 * _num(op["servidor_mes"]) * peso,
                      "energia": n_gw * _num(op["energia_anio_gateway"]),
                      "personal": 12 * _num(op["personal_mes"]) * peso,
                      "reserva": valor * _num(op["reserva_danos_pct"]) / 100}
            serie.append(fila_a)
            for c, v in fila_a.items():
                anual[a - 1][c] += v
        acum = [sum(sum(x.values()) for x in serie[:h]) for h in range(1, anios + 1)]
        por_fila[f["id"]] = {"id": f["id"], "quebrada": f["quebrada"], "comuna": f.get("comuna", "—"),
                             "fase": int(_num(f.get("fase"), 1)), "quebradas": nq, "sensores": n["sensor"],
                             "inversion": round(valor + inst),
                             **{f"total_{h}": round(acum[h - 1]) for h in HORIZONTES if h <= anios}}

    for a in anual:
        a["total"] = sum(a[c] for c in CATEGORIAS)
    acum, s = [], 0.0
    for a in anual:
        s += a["total"]
        acum.append(s)
    for i, a in enumerate(anual):
        a["acumulado"] = acum[i]
        for k in list(a):
            if k != "anio":
                a[k] = round(a[k])

    def agrupar(clave: str) -> list[dict]:
        g: dict = {}
        for r in por_fila.values():
            k = r[clave]
            x = g.setdefault(k, {clave: k, "quebradas": 0, "sensores": 0, "inversion": 0,
                                 **{f"total_{h}": 0 for h in HORIZONTES if h <= anios}})
            for c in x:
                if c != clave:
                    x[c] += r[c]
        return sorted(g.values(), key=lambda x: str(x[clave]))

    return {"anual": anual, "horizontes": {h: round(acum[h - 1]) for h in HORIZONTES if h <= anios},
            "costo_equipo": {k: round(v) for k, v in costo_eq.items()},
            "inversion": round(anual[0]["equipos"] + anual[0]["instalacion"]),
            "operacion_anual": round(sum(anual[0][c] for c in ("mantencion", "conectividad", "servidor", "energia",
                                                               "personal", "reserva"))),
            "por_quebrada": list(por_fila.values()), "por_comuna": agrupar("comuna"), "por_fase": agrupar("fase"),
            "totales": {"quebradas": sum(r["quebradas"] for r in por_fila.values()),
                        "sensores": sum(r["sensores"] for r in por_fila.values())}}


# ------------------------------------------------------------------------------------------------- beneficio
def beneficio(cfg: dict | None = None, franja_m: int = 300, pesos: dict | None = None) -> dict:
    """CLP por habitante protegido por año y por punto de activo crítico (ponderado), por quebrada con geometría."""
    base = _beneficio_base()
    pesos = {**base.get("pesos", {}), **{k: _num(v) for k, v in (pesos or {}).items()}}
    res = calcular(cfg or config_inicial())
    costos_q = {r["id"]: r for r in res["por_quebrada"]}
    franja = str(franja_m if str(franja_m) in (base.get("quebradas") or [{}])[0].get("franjas", {}) else 300)
    filas = []
    for q in base.get("quebradas", []):
        c = costos_q.get(q["id"])
        pob = q["franjas"][franja]["poblacion"]
        puntos = sum(pesos.get(k, 0) * v for k, v in q["activos"].items())
        fila = {"id": q["id"], "quebrada": q["nombre"], "comuna": q["comuna"], "fase": q["fase"],
                "poblacion_franja": pob, "poblacion_urbana": q["franjas"][franja]["urbana"],
                "poblacion_rural": q["franjas"][franja]["rural"], "poblacion_cuenca": q.get("poblacion_cuenca"),
                "activos": q["activos"], "puntos_activos": puntos, "incluida": c is not None}
        for h in HORIZONTES:
            costo_anual = c[f"total_{h}"] / h if c else None
            fila[f"costo_anual_{h}"] = round(costo_anual) if costo_anual is not None else None
            fila[f"clp_hab_anio_{h}"] = round(costo_anual / pob) if costo_anual and pob else None
            fila[f"clp_punto_anio_{h}"] = round(costo_anual / puntos) if costo_anual and puntos else None
        filas.append(fila)
    incl = [f for f in filas if f["incluida"]]
    resumen = {}
    for h in HORIZONTES:
        ca = sum(f[f"costo_anual_{h}"] or 0 for f in incl)
        pob = sum(f["poblacion_franja"] for f in incl)
        pts = sum(f["puntos_activos"] for f in incl)
        resumen[h] = {"costo_anual": round(ca), "poblacion": pob, "puntos": pts,
                      "clp_hab_anio": round(ca / pob) if pob else None, "clp_punto_anio": round(ca / pts) if pts else None}
    return {"franja_m": int(franja), "franjas_disponibles": base.get("franjas_m", []), "pesos": pesos,
            "quebradas": filas, "resumen": resumen, "metodo": base.get("metodo"), "fuentes": base.get("fuentes", []),
            "poblacion_region_censo": base.get("poblacion_region_censo"),
            "activos_detalle": {q["id"]: q.get("activos_detalle", []) for q in base.get("quebradas", [])},
            "nota": "Solo las quebradas con geometría tienen población medida; los grupos «por definir» de las fases "
                    "2–4 suman costo pero no población hasta trazar sus cauces."}


# ------------------------------------------------------------------------------------------------- escenarios
def _nombre_archivo(nombre: str) -> Path:
    limpio = re.sub(r"[^a-zA-Z0-9áéíóúñÁÉÍÓÚÑ _-]", "", nombre).strip()[:60] or "escenario"
    return ESCENARIOS / f"{limpio}.json"


def guardar(nombre: str, cfg: dict) -> dict:
    ESCENARIOS.mkdir(parents=True, exist_ok=True)
    ruta = _nombre_archivo(nombre)
    ruta.write_text(json.dumps({"nombre": nombre, "config": cfg}, ensure_ascii=False), encoding="utf-8")
    return {"nombre": ruta.stem}


def escenarios() -> list[dict]:
    if not ESCENARIOS.exists():
        return []
    out = []
    for p in sorted(ESCENARIOS.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            out.append({"nombre": p.stem, "config": d["config"]})
        except (OSError, ValueError, KeyError):
            continue
    return out


def copia(cfg: dict) -> dict:
    return deepcopy(cfg)
