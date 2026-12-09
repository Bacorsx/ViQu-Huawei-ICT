"""Control de la corrida en vivo: escritura atómica con lectores concurrentes, estado parcial y PID reciclado."""
import json
import os
import subprocess
import sys
import threading
import time

import config as C
from comun import archivos, proceso
from simulacion import control


def test_escritura_atomica_aguanta_lectores_concurrentes(tmp_path):
    """Antes el terreno se caía con WinError 5 si la app leía terreno.json justo al reemplazarlo."""
    ruta = tmp_path / "estado.json"
    archivos.escribir_json_atomico(ruta, {"n": 0})
    fin = time.time() + 1.5
    errores = []

    def lector():
        while time.time() < fin:
            try:
                with open(ruta, encoding="utf-8") as f:     # mantiene el archivo abierto, como la app
                    json.load(f)
            except (OSError, ValueError):
                pass

    hilos = [threading.Thread(target=lector) for _ in range(3)]
    for h in hilos:
        h.start()
    n = 0
    while time.time() < fin:
        n += 1
        try:
            archivos.escribir_json_atomico(ruta, {"n": n})   # nunca lanza
        except Exception as e:                               # noqa: BLE001
            errores.append(e)
    for h in hilos:
        h.join()
    assert not errores
    assert archivos.leer_json(ruta)["n"] >= 1
    assert not list(tmp_path.glob("*.tmp"))                 # no deja temporales


def test_leer_json_sin_archivo_o_corrupto(tmp_path):
    assert archivos.leer_json(tmp_path / "no.json") == {}
    (tmp_path / "malo.json").write_text("{a medias", encoding="utf-8")
    assert archivos.leer_json(tmp_path / "malo.json", intentos=1) == {}


def _escribir_estado(nombre: str, d: dict):
    C.DIR_VIVO.mkdir(parents=True, exist_ok=True)
    archivos.escribir_json_atomico(C.DIR_VIVO / f"{nombre}.json", d)


def test_estado_parcial_con_el_terreno_caido():
    _escribir_estado("terreno", {"t_real": time.time() - 300})              # dejó de latir hace 5 min
    _escribir_estado("central", {"t_real": time.time()})
    (C.DIR_VIVO / "terreno.log").write_text("PermissionError: [WinError 5] Acceso denegado\n", encoding="utf-8")
    e = control.estado()
    assert e["activa"] and not e["sana"] and e["parcial"]
    assert list(e["caidos"]) == ["terreno"] and "WinError 5" in e["caidos"]["terreno"]


def test_detenida_a_proposito_no_es_parcial():
    _escribir_estado("terreno", {"t_real": 0, "detenido": True})
    _escribir_estado("central", {"t_real": 0, "detenido": True})
    e = control.estado()
    assert not e["activa"] and not e["parcial"]


def test_pid_reciclado_no_se_toma_por_nuestro():
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"])
    try:
        creado = proceso.creado(p.pid)
        assert creado is not None
        assert proceso.es_el_mismo(p.pid, creado)
        assert not proceso.es_el_mismo(p.pid, creado + 1)                   # mismo PID, otro proceso
    finally:
        p.kill()
        p.wait()
    assert not proceso.es_el_mismo(p.pid, creado)


def test_procesos_json_antiguo_se_entiende():
    C.DIR_VIVO.mkdir(parents=True, exist_ok=True)
    archivos.escribir_json_atomico(C.DIR_VIVO / "procesos.json", {"terreno": 123, "central": 456})
    assert control._procesos() == {"terreno": {"pid": 123, "creado": None}, "central": {"pid": 456, "creado": None}}


def test_candado_impide_dos_inicios_a_la_vez():
    with control._candado():
        try:
            with control._candado():
                raise AssertionError("debió negarse")
        except RuntimeError as e:
            assert "ya se está iniciando" in str(e)
    assert not control.CANDADO.exists()
    os.environ.get("EDGE_VIVO")                                            # usa datos/_pruebas (conftest)
