"""Graba los 3 escenarios del modo demo/feria (normal, intermedio, catastrófico) como fixtures del contrato /api/v1.

  python -m herramientas.grabar_contrato      # escribe frontend/public/demo/{comun,normal,intermedio,catastrofico}.json

Toma las ventanas de 12 h que eligió simulacion/demo.py (demo/escenarios.json) y, para cada paso de 5 min, calcula el
estado con central/oro.py igual que el servidor en vivo, con la previsión fuera de pliegue del modelo vigente. Así la
demo usa EXACTAMENTE el mismo contrato y la misma lógica que el servidor: el visualizador no sabe la diferencia, salvo
por la franja «DEMO» (contexto.modo = "demo"). pruebas/test_fixtures_contrato.py valida las fixtures contra el
contrato para que el mock nunca se desvíe del servidor.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd
from fastapi.encoders import jsonable_encoder

import config as C
from central import api_v1, capas, contrato as K, oro, protocolo

SALIDA = C.FRONTEND_DIST.parent / "public" / "demo"


def _guardar(nombre: str, datos) -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(jsonable_encoder(datos), ensure_ascii=False, separators=(",", ":"))
    (SALIDA / f"{nombre}.json").write_text(txt, encoding="utf-8")
    return len(txt)


def comun() -> dict:
    ctx = api_v1.contexto()
    ctx.update(modo="demo", hora_dato=None,
               simulacion={"corriendo": False, "modo": None, "escenario": None, "factor": None, "progreso": None,
                           "pausa": False})
    return {"generado": datetime.now(timezone.utc), "contexto": K.Contexto(**ctx),
            "quebradas": [K.Quebrada(**q) for q in oro.quebradas()],
            "capas": capas.capas("santa-gracia"), "perfil": K.Perfil(**oro.perfil("santa-gracia")),
            "fuentes": [K.FuenteExternaAPI(**f) for f in api_v1.ver_fuentes()],
            "transporte": K.Transporte(**api_v1.transporte()),
            "pasos": protocolo.PASOS, "acciones": protocolo.ACCION, "senapred": protocolo.SENAPRED}


def escenario(clave: str, info: dict) -> dict:
    ini, fin = pd.Timestamp(info["inicio"]), pd.Timestamp(info["fin"])
    prev = pd.read_parquet(C.RAIZ / "demo" / f"{clave}_prevision.parquet")
    prev["ts"] = pd.to_datetime(prev["ts"], utc=True)
    prev["banda_inf_cm"] = prev["nivel_pred_cm"]       # la previsión fuera de pliegue no guarda banda
    prev["banda_sup_cm"] = prev["nivel_pred_cm"]
    cuadros = []
    for t in pd.date_range(ini, fin, freq="5min"):
        e = oro.estado(ref=t.to_pydatetime(), prev=prev, tr="internet", iso=None)
        cuadros.append(K.Estado(**e))
    ids = [e["id"] for e in oro.estaciones() if e["rol"] == "sensor"]
    vars_ = list(oro.SERIES)
    series = [K.Serie(**oro.serie(i, (fin - ini).total_seconds() / 3600 + 0.1, vars_, hasta=fin.to_pydatetime()))
              for i in ids]
    alertas, previo = [], {}
    for c in cuadros:
        for l in c.estaciones:
            if previo.get(l.node_id) not in (None, l.severidad):
                alertas.append(K.AlertaOperativa(ts=c.hora_servidor, node_id=l.node_id, estado=l.severidad.replace("_SC", ""),
                                                 severidad=l.severidad, senapred=l.senapred,
                                                 cambio=f"{previo[l.node_id]}→{l.severidad}",
                                                 confirmado=l.severidad != "ROJO_SC", mensaje=l.motivos or None))
            previo[l.node_id] = l.severidad
    return {"clave": clave, "nombre": info["nombre"], "texto": info["texto"], "origen": info["origen"],
            "inicio": ini, "fin": fin, "cuadros": cuadros, "series": series, "alertas": alertas}


def main():
    esc = json.loads((C.RAIZ / "demo" / "escenarios.json").read_text(encoding="utf-8"))
    print("comun", _guardar("comun", comun()), "B")
    for clave, info in esc.items():
        d = escenario(clave, info)
        print(clave, len(d["cuadros"]), "cuadros,", len(d["alertas"]), "cambios,", _guardar(clave, d), "B")
    _guardar("indice", [{"clave": k, "nombre": v["nombre"], "texto": v["texto"]} for k, v in esc.items()])


if __name__ == "__main__":
    main()
