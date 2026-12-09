"""El estado consolidado nunca se cae por datos faltantes (fallo del 2026-11-15: vib_nivel = None tumbaba /estado y
el mapa se quedaba sin sensores durante la simulación de la catástrofe de julio de 2026)."""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from central import contrato as K
from central import oro

REF = datetime(2026, 7, 17, 23, 30, tzinfo=timezone.utc)


def _falso(ult: pd.DataFrame, prev: pd.DataFrame | None = None, radio: pd.DataFrame | None = None):
    def df(sql, p=()):
        if "FROM gold_serie_5min" in sql:
            return ult
        if "FROM silver_lecturas" in sql:
            return radio if radio is not None else pd.DataFrame()
        if "FROM gold_predicciones" in sql:
            return prev if prev is not None else pd.DataFrame()
        return pd.DataFrame()
    return df


def _fila(nid, **kw):
    base = {"node_id": nid, "ts": pd.Timestamp("2026-07-17 23:25", tz="UTC"), "nivel_cm": 7.9,
            "subida_15min_cm": None, "lluvia_1h_mm": None, "lluvia_6h_mm": np.nan, "humedad_pct": None,
            "vib_nivel": None, "bateria_mv": None, "alerta": None, "motivos": None}
    base.update(kw)
    return base


def test_filas_con_none_y_nan_no_tumban_el_estado(monkeypatch):
    ult = pd.DataFrame([_fila(1), _fila(3, vib_nivel=np.nan, alerta="AMARILLO", subida_15min_cm=12.0)])
    radio = pd.DataFrame([{"node_id": 1, "saltos": None, "via_node": np.nan, "rssi_dbm": None, "snr_db": np.nan,
                           "latencia_s": None}])
    prev = pd.DataFrame([{"node_id": 3, "ts": pd.Timestamp("2026-07-17 23:25", tz="UTC"), "horizonte_min": 15,
                          "nivel_pred_cm": 20.0, "banda_inf_cm": None, "banda_sup_cm": np.nan, "alerta_roja": None}])
    monkeypatch.setattr(oro, "_df", _falso(ult, prev, radio))
    e = K.Estado(**oro.estado(ref=REF, tr="internet"))
    l1, l3 = (next(x for x in e.estaciones if x.node_id == n) for n in (1, 3))
    assert l1.vib_nivel is None and l1.severidad == "GRIS" and l1.nivel_cm == 7.9
    assert l3.severidad == "AMARILLO" and l3.tasa_cm_min == 0.8
    assert l3.prevision[0].banda_inf_cm == 20.0 and l3.prevision[0].alerta_roja is False


def test_base_vacia_da_gris(monkeypatch):
    monkeypatch.setattr(oro, "_df", _falso(pd.DataFrame()))
    e = K.Estado(**oro.estado(ref=REF, tr="internet"))
    assert e.peor == "GRIS" and all(l.severidad == "GRIS" for l in e.estaciones)


def test_alerta_desconocida_no_rompe(monkeypatch):
    monkeypatch.setattr(oro, "_df", _falso(pd.DataFrame([_fila(1, alerta="RARO")])))
    e = K.Estado(**oro.estado(ref=REF, tr="internet"))
    assert next(x for x in e.estaciones if x.node_id == 1).severidad == "GRIS"
