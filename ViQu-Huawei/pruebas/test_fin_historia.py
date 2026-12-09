"""El fin de la historia de entrenamiento sale del paquete, nunca del MAX(ts) global de una base con corridas en vivo
(en ViQu se infirió 2026-11-13 y las limpiezas de corridas anteriores dejaron de funcionar)."""
import json

import pandas as pd

from simulacion import control


def test_sin_archivo_local_se_lee_el_paquete(monkeypatch, tmp_path):
    monkeypatch.setattr(control, "LIMITE", tmp_path / "limite_historia.json")
    paquete = json.loads((control.C.RAIZ / "paquete" / "datos" / "limite_historia.json").read_text(encoding="utf-8"))
    fin = control.fin_historia()
    assert fin == pd.Timestamp(paquete["fin"])
    assert fin < pd.Timestamp("2003-01-01", tz="UTC")
    assert (tmp_path / "limite_historia.json").exists()            # queda fijado para la próxima vez
    assert control.limite_borrado() < pd.Timestamp("2003-01-01", tz="UTC")
