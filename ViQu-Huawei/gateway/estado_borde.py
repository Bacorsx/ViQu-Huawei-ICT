"""Pantalla del gateway: lo que decide y pronostica el borde, publicado para la app (rama ViQu-Huawei).

Antes, el pronóstico del modelo de borde y su explicación quedaban solo en el gateway (y en la copia a IoTDA): la app
no los mostraba. Ahora el gateway publica una instantánea de su capa crítica cada pocos segundos:

  * en el mismo equipo (kit de la maqueta, simulación en vivo): datos/…/estado_borde.json, que lee la central;
  * con la central en otro equipo: el reenviador la envía por el mismo enlace mTLS (POST /central/borde).

La central la sirve en GET /api/v1/borde y la app la muestra en la pantalla del gateway (#/gateway, la pantalla de 7"
del kit) y en la franja de decisión del COGRID. Es la misma información con que el gateway decide: no se recalcula.
"""
from __future__ import annotations

import time
from pathlib import Path

import config as C
from comun import archivos
from comun import perfiles as PF
from comun.reglas import ORDEN

NOMBRE = "estado_borde.json"
VIGENCIA_S = 30.0              # una instantánea más vieja se muestra como «sin dato reciente del gateway»


def _sev(st) -> str:
    if st.estado == "ROJO" and not st.confirmado:
        return "ROJO_SC"
    return st.estado


def instantanea(capa, pronosticador=None, extra: dict | None = None) -> dict:
    """Estado de cada sensor de la capa crítica, con su último pronóstico y explicación (unidades del sitio)."""
    perfil = getattr(pronosticador, "perfil", None) or PF.obtener()
    sensores = []
    for nid, st in sorted(capa.sensores.items()):
        u = st.ultimo or {}
        p = capa.pronostico.get(nid)
        sensores.append({
            "node_id": nid, "codigo": f"N{nid:02d}", "nombre": capa.nodos.get(nid, {}).get("nombre", f"N{nid:02d}"),
            "estado": _sev(st), "confirmado": bool(st.confirmado), "sin_senal": bool(st.silencio),
            "t_ult": st.t_ult, "nivel_cm": u.get("nivel_kf"), "subida_cm": u.get("subida_15min"),
            "lluvia_1h_mm": u.get("lluvia_1h"), "vib_nivel": u.get("vib_nivel"),
            "prob_flujo_regional": u.get("prob_flujo_regional"), "prob_flujo_rango": u.get("prob_flujo_rango"),
            "isoterma_m": u.get("isoterma_m"), "isoterma_origen": u.get("isoterma_origen"),
            "motivos": list(st.motivos)[:5],
            "pronostico": {k: v for k, v in p.items() if k != "t"} if p else None,
            "pronostico_t": p.get("t") if p else None,
        })
    peor = max((s["estado"] for s in sensores), key=lambda e: ORDEN.get("ROJO" if e == "ROJO_SC" else e, -1),
               default="GRIS")
    return {"t": time.time(), "t_dato": max((s["t_ult"] or 0 for s in sensores), default=None),
            "peor": peor,
            "perfil": {"id": perfil.id, "nombre": perfil.nombre, "tipo": perfil.tipo, "region": perfil.region,
                       "escala_tiempo": perfil.escala_tiempo, "escala_nivel": perfil.escala_nivel,
                       "rojo_cm": C.ALERTA["rojo"]["nivel_cm"], "amarillo_cm": C.ALERTA["amarillo"]["nivel_cm"],
                       "calibrado": bool(getattr(pronosticador, "calibracion", None))},
            "modelo": {"backend": getattr(pronosticador, "backend", None),
                       "motor": getattr(getattr(pronosticador, "mlp", None), "meta", {}).get("motor")
                       if pronosticador is not None else None,
                       "disponible": pronosticador is not None},
            "isoterma": capa.isoterma.estado(time.time()) if getattr(capa, "isoterma", None) is not None else None,
            "sitio": {"id": C.SITIO["id"], "nombre": C.SITIO.get("nombre"), "tipo_fenomeno": C.SITIO["tipo_fenomeno"],
                      "umbral_regional": C.SITIO.get("umbral_regional")},
            "sensores": sensores, **(extra or {})}


def publicar(inst: dict, ruta: Path | None = None) -> bool:
    if ruta is None:                                     # en la nube: también en Redis (comun/cache.py), si está
        from comun import cache
        cache.poner("estado_borde", inst, ttl_s=10 * VIGENCIA_S)
    return archivos.escribir_json_atomico(ruta or C.DATOS / NOMBRE, inst)


def leer() -> dict | None:
    """La instantánea más reciente entre la del gateway local (datos/) y la de la simulación en vivo (datos/vivo/)."""
    from comun import cache
    candidatos = [r for r in {C.DATOS / NOMBRE, C.DIR_VIVO / NOMBRE} if r.exists()]
    d = archivos.leer_json(max(candidatos, key=lambda p: p.stat().st_mtime)) if candidatos else None
    compartido = cache.leer("estado_borde")              # otro proceso de la central pudo recibirla (Redis)
    if compartido and float(compartido.get("t") or 0) > float((d or {}).get("t") or 0):
        d = compartido
    if not d:
        return None
    edad = time.time() - float(d.get("t") or 0)
    return {**d, "edad_s": round(edad, 1), "vigente": edad <= VIGENCIA_S}
