"""Claves de acceso (comun/credenciales.py) y descarga de la DMC (herramientas/descargar_fuentes.py), sin red."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config as C  # noqa: E402
from comun import credenciales as CR  # noqa: E402
from herramientas import descargar_fuentes as DF  # noqa: E402

TOKEN = "abcd1234efgh5678"


def _archivo(tmp_path, dmc=None):
    p = tmp_path / "credenciales.json"
    p.write_text(json.dumps({"dmc": dmc or {"usuario": "persona@correo.cl", "token": TOKEN}, "open_meteo": {"apikey": ""}}), encoding="utf-8")
    return p


def test_lee_el_archivo_y_el_entorno_tiene_prioridad(tmp_path, monkeypatch):
    for v in ("DMC_USUARIO", "DMC_TOKEN"):
        monkeypatch.delenv(v, raising=False)
    p = _archivo(tmp_path)
    assert CR.obtener("dmc", p) == {"usuario": "persona@correo.cl", "token": TOKEN}
    monkeypatch.setenv("DMC_TOKEN", "otro-token-9999")
    assert CR.obtener("dmc", p)["token"] == "otro-token-9999"


def test_la_plantilla_sin_completar_no_cuenta_como_clave(tmp_path, monkeypatch):
    for v in ("DMC_USUARIO", "DMC_TOKEN", "OPEN_METEO_APIKEY"):
        monkeypatch.delenv(v, raising=False)
    assert CR.obtener("dmc", CR.PLANTILLA) is None
    assert CR.obtener("open_meteo", CR.PLANTILLA) is None


def test_el_estado_no_muestra_la_clave_ni_el_correo(tmp_path, monkeypatch):
    for v in ("DMC_USUARIO", "DMC_TOKEN"):
        monkeypatch.delenv(v, raising=False)
    e = CR.estado(_archivo(tmp_path))
    texto = json.dumps(e)
    assert e["dmc"]["configurada"] and e["dmc"]["clave"] == "…5678"
    assert TOKEN not in texto and "persona@correo.cl" not in texto


def test_git_ignora_el_archivo_de_claves():
    try:
        repo = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=C.RAIZ, capture_output=True,
                              text=True).stdout.strip() == "true"
    except OSError:                                # sin git (p. ej. descargado como .zip)
        repo = False
    if not repo:                                   # sin repositorio: basta con que la regla esté en .gitignore
        reglas = (C.RAIZ / ".gitignore").read_text(encoding="utf-8").split()
        assert "credenciales.json" in reglas
        return
    r = subprocess.run(["git", "check-ignore", "-q", str(C.RAIZ / "credenciales.json")], cwd=C.RAIZ, capture_output=True)
    assert r.returncode == 0                       # 0 = ignorado


def test_sin_clave_la_descarga_termina_sin_error(monkeypatch, tmp_path):
    monkeypatch.setattr(DF, "DIR", tmp_path)
    monkeypatch.setattr(DF, "ESTADO", tmp_path / "estado.json")
    monkeypatch.setattr(CR, "obtener", lambda *a, **k: None)
    r = DF.descargar()
    assert r["dmc"]["ok"] is False and "falta la clave" in r["dmc"]["mensaje"]
    assert DF.probar()["ok"] is False


def test_estado_de_fuentes_para_la_app_sin_claves(monkeypatch, tmp_path):
    monkeypatch.setattr(CR, "ARCHIVO", _archivo(tmp_path))
    for v in ("DMC_USUARIO", "DMC_TOKEN"):
        monkeypatch.delenv(v, raising=False)
    texto = json.dumps(DF.estado_fuentes())
    assert TOKEN not in texto and "persona@correo.cl" not in texto
    ids = {f["id"] for f in DF.estado_fuentes()["fuentes"]}
    assert {"dmc", "ceaza", "open_meteo", "dga", "cr2", "sernageomin"} <= ids


def test_estaciones_de_la_region_y_serie_horaria():
    # estructura del ejemplo de la documentación de la DMC (getEstacionesRedEma, getDatosRecientesEma)
    est = {"estaciones": 3, "datosEstacion": [
        {"codigoNacional": 290004, "nombreEstacion": "La Florida, La Serena Ap.", "latitud": "-29.91", "longitud": "-71.20",
         "altura": 142, "NombreRegion": "Coquimbo"},
        {"codigoNacional": 330020, "nombreEstacion": "Quinta Normal", "latitud": "-33.44", "longitud": "-70.68", "altura": 527,
         "NombreRegion": "Metropolitana"}]}
    r = DF.estaciones_region(est)
    assert [x["codigo"] for x in r] == ["290004"] and r[0]["altura_m"] == 142
    regs = [{"momento": f"2017-05-12 {h:02d}:{m:02d}:00", "temperatura": "8.0", "aguaCaidaDelMinuto": "0.0",
             "aguaCaida6Horas": "12.0" if (h % 6 == 0 and m == 0) else "0"} for h in range(0, 24) for m in (0, 15, 30, 45)]
    s = DF.serie_horaria([{"datos": regs}][0]["datos"])
    assert s["resolucion_lluvia"] == "6 h"
    assert abs(sum(s["lluvia"].values()) - 12.0 * 4) < 1e-6        # 4 cortes de 6 h en el día
    assert all(abs(v - 8.0) < 1e-9 for v in s["temp"].values())
    minuto = [{"momento": f"2017-05-12 10:{m:02d}:00", "aguaCaidaDelMinuto": "0.2"} for m in range(60)]
    s2 = DF.serie_horaria(minuto)
    assert s2["resolucion_lluvia"] == "minuto" and abs(sum(s2["lluvia"].values()) - 12.0) < 1e-6
