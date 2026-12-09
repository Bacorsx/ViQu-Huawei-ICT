"""Mueve la historia simulada de entrenamiento a fechas antiguas (año 2000), sin tocar sus datos.

Por qué: la historia de entrenamiento es simulada y tiene fechas propias. Si cae en fechas reales (2026–2027), choca
con las corridas en vivo, que ahora usan fechas reales: el modo 1:1 corre a la hora de hoy y las catástrofes
documentadas en su fecha (2015, 2017, 2026). La corrida en vivo borra todo lo posterior a su inicio, y se llevaría
parte de la historia. Con la historia en 2000–2001 no se tocan nunca, y CEAZA-Met (desde 2004) tampoco se cruza.

Mueve las columnas de tiempo de las tablas de la simulación por un número exacto de semanas (se conserva el día de
la semana y la hora del día, que es lo único que usa el modelo: hora_sin y hora_cos). No toca:
  - el esquema historico ni gold_hist_* (lluvia y eventos REALES, con su fecha real);
  - bronze_trama.recibido (hora real en que la central lo recibió) ni migracion.

El modelo no cambia y no se reentrena; la huella de los datos (central/modelo.py) tampoco cambia.

  python -m herramientas.mover_historia            # si la historia empieza después de 2003, la mueve a 2000
  python -m herramientas.mover_historia --ver      # solo muestra el rango actual
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config as C  # noqa: E402

DESTINO = pd.Timestamp("2000-04-15", tz="UTC")     # inicio buscado de la historia
LIMITE_ANTIGUA = pd.Timestamp("2003-01-01", tz="UTC")
COLUMNAS = {                                        # tabla → columnas de tiempo SIMULADO
    "bronze_trama": ["ts", "rx"], "silver_lecturas": ["ts"], "silver_estado_nodos": ["ts"],
    "gold_serie_5min": ["ts"], "gold_alerta": ["ts"], "gold_bateria_1h": ["ts"], "gold_eventos": ["ts_inicio", "ts_fin"],
    "gold_predicciones": ["ts"], "gold_predicciones_hist": ["ts"], "gold_red": ["ts_ultima"],
}
JSON_FECHAS = {                                     # archivo de datos/ → claves con fechas simuladas
    "limite_historia.json": ["fin"], "escenarios/historicas.json": ["inicio"], "escenarios/tormentas.json": ["inicio"],
    "escenarios/aluviones.json": ["llegada"],
}


def rango() -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    from comun import almacen
    if "bronze_trama" not in almacen.tablas():
        return None, None
    r = almacen.consultar("SELECT MIN(ts) AS a, MAX(ts) AS b FROM bronze_trama").iloc[0]
    return (None, None) if pd.isna(r["a"]) else (pd.Timestamp(r["a"]), pd.Timestamp(r["b"]))


def dias_a_mover(inicio: pd.Timestamp) -> int:
    """Semanas completas (múltiplo de 7 días) para que la historia empiece cerca de DESTINO."""
    return int(((inicio.tz_convert("UTC") - DESTINO) / pd.Timedelta(days=7)).__floor__()) * 7


def _mover_json(dias: int) -> list[str]:
    hechos = []
    for rel, claves in JSON_FECHAS.items():
        p = C.DATOS / rel
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))

        def mover(x):
            if isinstance(x, dict):
                return {k: (str(pd.Timestamp(v) - pd.Timedelta(days=dias)) if k in claves and v else mover(v))
                        for k, v in x.items()}
            if isinstance(x, list):
                return [mover(v) for v in x]
            return x
        p.write_text(json.dumps(mover(d), indent=1, ensure_ascii=False), encoding="utf-8")
        hechos.append(rel)
    return hechos


def mover(forzar: bool = False) -> dict:
    """Mueve la historia si empieza después de 2003 (si ya está en fechas antiguas, no toca nada). Devuelve qué hizo."""
    from comun import almacen
    a, b = rango()
    if a is None:
        return {"movida": False, "motivo": "la base no tiene historia"}
    # se decide por el INICIO: después de la historia puede haber corridas en vivo con fechas reales (2015–2026)
    if a < LIMITE_ANTIGUA and not forzar:
        return {"movida": False, "motivo": f"la historia ya empieza en fechas antiguas ({a:%Y-%m-%d})"}
    from simulacion import control
    fin = control.fin_historia() or b
    control.detener()
    # lo de corridas en vivo anteriores (después de la historia) se borra: se vuelve a generar al iniciar otra
    control.borrar_vivo(pd.Timestamp(fin) + pd.Timedelta(minutes=1))
    dias = dias_a_mover(a)
    existentes = set(almacen.tablas())
    c = almacen.PG.conexion()
    with c.transaction():
        for tabla, cols in COLUMNAS.items():
            if tabla not in existentes:
                continue
            asign = ", ".join(f'"{x}" = "{x}" - make_interval(hours => {dias * 24})' for x in cols)   # horas exactas: «days» sigue la hora local y el cambio de horario juntaría dos instantes
            c.execute(f'UPDATE "{tabla}" SET {asign}')
    archivos = _mover_json(dias)
    a2, b2 = rango()
    return {"movida": True, "dias": dias, "antes": f"{a:%Y-%m-%d} → {b:%Y-%m-%d}", "ahora": f"{a2:%Y-%m-%d} → {b2:%Y-%m-%d}",
            "json": archivos}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ver", action="store_true")
    ap.add_argument("--forzar", action="store_true")
    a = ap.parse_args()
    if a.ver:
        print(rango())
        return 0
    print(json.dumps(mover(a.forzar), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
