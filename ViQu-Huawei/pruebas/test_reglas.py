"""Reglas del semáforo con el geófono (comun/reglas.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comun.reglas import evaluar  # noqa: E402


def test_sin_geofono_igual_que_antes():
    assert evaluar(10, 0, 0)[0] == "VERDE"
    assert evaluar(85, 0, 0)[0] == "ROJO"


def test_geofono_solo_no_da_rojo():
    # un sismo o un camión también mueven el suelo: el rojo lo ponen el nivel o el cable de ruptura
    estado, motivos = evaluar(10, 0, 0, False, vib_nivel=2)
    assert estado == "AMARILLO" and "confirmar con el nivel" in motivos[0]
    assert evaluar(10, 0, 0, False, vib_nivel=1)[0] == "AMARILLO"


def test_cable_de_ruptura_da_rojo():
    assert evaluar(10, 0, 0, True)[0] == "ROJO"


def test_sin_dato_de_nivel_es_gris():
    assert evaluar(float("nan"), float("nan"), 0, dato_dudoso=True)[0] == "GRIS"


if __name__ == "__main__":
    for nombre, f in list(globals().items()):
        if nombre.startswith("test_"):
            f(); print("OK", nombre)
