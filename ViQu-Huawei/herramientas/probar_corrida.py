"""Prueba de punta a punta de la simulación tal como la ve el visualizador (lo que falló el 2026-11-15).

  python -m herramientas.probar_corrida                 # catástrofe 2026-07 y tormenta, ×300, 90 s cada una
  python -m herramientas.probar_corrida --segundos 60 --solo tormenta

Levanta el servicio (lanzador/servicio.py), inicia cada corrida con el servicio como padre y consulta /api/v1/estado
cada 3 s: exige respuesta 200 en TODOS los ciclos, que el dato llegue fresco y que las estaciones tengan severidad y
nivel. Al final detiene la corrida (el servicio queda como estaba).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

from lanzador import servicio
from simulacion import control

CASOS = {"catastrofe": {"modo": "catastrofe", "evento": "2026-07-santa-gracia", "situacion": "tormenta"},
         "tormenta": {"modo": "escenario", "evento": None, "situacion": "tormenta"}}


def _get(url: str) -> tuple[int, dict | str]:
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300]
    except Exception as e:                                         # noqa: BLE001
        return 0, str(e)


def probar(nombre: str, segundos: float, factor: float, url: str, padre: int) -> dict:
    c = CASOS[nombre]
    control.iniciar(situacion=c["situacion"], factor=factor, modo=c["modo"], evento=c["evento"], padre=padre)
    fallos, frescos, con_color, ciclos, ultimo = [], 0, 0, 0, None
    fin = time.time() + segundos
    time.sleep(8)                                                  # primer ciclo de la central
    while time.time() < fin:
        codigo, e = _get(url + "/api/v1/estado")
        ciclos += 1
        if codigo != 200 or not isinstance(e, dict):
            fallos.append(f"HTTP {codigo}: {e}")
        else:
            ls = e["estaciones"]
            frescos += all(not l["frescura"]["vieja"] for l in ls)
            con_color += all(l["severidad"] != "GRIS" and l["nivel_cm"] is not None for l in ls)
            ultimo = {l["node_id"]: (l["severidad"], l["nivel_cm"], len(l["prevision"])) for l in ls}
        time.sleep(3)
    control.detener()
    r = {"corrida": nombre, "ciclos": ciclos, "fallos": fallos[:5], "frescos": frescos, "con_color": con_color,
         "ultimo": ultimo}
    r["ok"] = not fallos and frescos >= ciclos * 0.6 and con_color >= ciclos * 0.6
    return r


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--segundos", type=float, default=90)
    ap.add_argument("--factor", type=float, default=300)
    ap.add_argument("--solo", choices=list(CASOS))
    a = ap.parse_args(argv)
    s = servicio.iniciar()
    ok = True
    for n in ([a.solo] if a.solo else list(CASOS)):
        r = probar(n, a.segundos, a.factor, s["url"], s["pid"])
        print(json.dumps(r, ensure_ascii=False, default=str), flush=True)
        ok &= r["ok"]
    print("RESULTADO:", "OK" if ok else "FALLA")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
