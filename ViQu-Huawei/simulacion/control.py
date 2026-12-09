"""Control de la corrida en vivo: inicia, detiene y consulta los dos procesos que la forman.

  terreno   python -m simulacion.en_vivo      nodos N01 y N03, repetidor N02 y gateway (todo simulado)
  central   python -m central.pipeline vivo   este equipo: Bronze recibido → Silver → Gold → predicción

Lo usan «Abrir app.exe» (visualizacion/abrir.py) y la capa 1 de la app. La corrida en vivo empieza (hora del escenario)
justo después de la historia de entrenamiento, así que no la pisa: al iniciar una corrida nueva se borra de la base
solo lo de la corrida anterior (filas con ts ≥ inicio). Cada proceso publica su estado en datos/vivo/*.json.

  python -m simulacion.control iniciar --situacion tormenta --factor 60
  python -m simulacion.control estado
  python -m simulacion.control detener
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

import pandas as pd

import config as C
from comun import archivos, proceso

CONTROL = C.DIR_VIVO / "control.json"
PROCESOS = C.DIR_VIVO / "procesos.json"
LIMITE = C.DATOS / "limite_historia.json"      # fin de la historia de entrenamiento (lo escribe central.pipeline)
LATIDO_S = 20                                  # un proceso sin publicar estado en este tiempo se da por caído
# tablas con lo de la corrida en vivo: (tabla, columna de tiempo)
TABLAS_VIVO = [("bronze_trama", "ts"), ("gold_alerta", "ts"), ("silver_lecturas", "ts"), ("silver_estado_nodos", "ts"),
               ("gold_serie_5min", "ts"), ("gold_eventos", "ts_inicio"), ("gold_bateria_1h", "ts")]


def _leer(ruta) -> dict:
    return archivos.leer_json(ruta)


def _escribir(ruta, datos: dict) -> None:
    if not archivos.escribir_json_atomico(ruta, datos):
        raise OSError(f"no se pudo escribir {ruta} (archivo tomado por otro proceso)")


def fin_historia() -> pd.Timestamp | None:
    """Último instante de la historia de entrenamiento (sin la corrida en vivo)."""
    d = _leer(LIMITE)
    if d.get("fin"):
        return pd.Timestamp(d["fin"])
    # el paquete instalado trae el límite real de la historia: nunca inferirlo de una base que ya tenga corridas en
    # vivo (en ViQu se infirió 2026-11-13 de una corrida copiada y las limpiezas dejaron de funcionar)
    del_paquete = _leer(C.RAIZ / "paquete" / "datos" / "limite_historia.json")
    if del_paquete.get("fin"):
        marcar_fin_historia(pd.Timestamp(del_paquete["fin"]))
        return pd.Timestamp(del_paquete["fin"])
    from comun import almacen
    if "bronze_trama" not in almacen.tablas():
        return None
    # la historia de entrenamiento vive en 2000–2001 (herramientas/mover_historia.py): solo se mira antes de 2003
    u = almacen.consultar("SELECT MAX(ts) AS u FROM bronze_trama WHERE ts < '2003-01-01'")["u"].iloc[0]
    if pd.isna(u):
        return None
    marcar_fin_historia(pd.Timestamp(u))        # primera vez: antes no había corridas en vivo
    return pd.Timestamp(u)


def marcar_fin_historia(u: pd.Timestamp) -> None:
    _escribir(LIMITE, {"fin": pd.Timestamp(u).isoformat()})


def inicio_vivo(modo: str = "escenario", evento: str | None = None) -> pd.Timestamp:
    """Hora real de arranque: ahora (escenario de práctica y modo 1:1) o el inicio de la catástrofe documentada.
    La historia de entrenamiento está en 2000–2001 (herramientas/mover_historia.py), así que no se cruzan."""
    if modo == "catastrofe" and evento:
        from simulacion import catastrofes
        return catastrofes.evento(evento)["inicio_ts"]
    return pd.Timestamp.now(tz="UTC").floor("min")


def limite_borrado() -> pd.Timestamp:
    """Desde dónde se borra lo de corridas en vivo anteriores: justo después de la historia de entrenamiento."""
    u = fin_historia()
    if u is None:
        return pd.Timestamp("2003-01-01", tz="UTC")
    u = u.tz_convert("UTC") if u.tzinfo else u.tz_localize("UTC")
    return u + pd.Timedelta(minutes=1)


def borrar_vivo(desde: pd.Timestamp) -> None:
    """Quita de la base lo de corridas en vivo anteriores (nunca toca la historia, que termina antes de `desde`)."""
    from comun import almacen
    existentes = set(almacen.tablas())
    for tabla, col in TABLAS_VIVO:
        if tabla in existentes and almacen.filas("SELECT 1 FROM information_schema.columns WHERE table_name = ? "
                                                 "AND column_name = ?", [tabla, col]):
            almacen.ejecutar(f'DELETE FROM {tabla} WHERE "{col}" >= ?', [desde])


def _seq_siguiente(desde: pd.Timestamp) -> dict[int, int]:
    """Cada nodo sigue su secuencia después de la historia (el firmware reserva el seq en la flash, docs/TRAMA.md §4);
    la central identifica cada trama por (node_id, seq)."""
    from comun import almacen
    if "bronze_trama" not in almacen.tablas():
        return {}
    df = almacen.consultar("SELECT node_id, MAX(seq) AS s FROM bronze_trama WHERE ts < ? GROUP BY node_id", [desde])
    return {int(n): int(s) + 1 for n, s in zip(df["node_id"], df["s"])}


def cambiar(**valores) -> dict:
    """Actualiza control.json (pausa, factor, apagados, sin_enlace, detener). Lo leen los dos procesos."""
    c = _leer(CONTROL) | valores
    _escribir(CONTROL, c)
    return c


def control() -> dict:
    return _leer(CONTROL)


def _vivo(estado: dict) -> bool:
    return bool(estado) and time.time() - float(estado.get("t_real", 0)) < LATIDO_S


def cola_log(nombre: str, lineas: int = 12) -> str:
    """Últimas líneas del registro de un proceso de la corrida (para mostrar por qué se cayó)."""
    try:
        texto = (C.DIR_VIVO / f"{nombre}.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(texto.strip().splitlines()[-lineas:])


def _procesos() -> dict[str, dict]:
    """procesos.json → {nombre: {pid, creado}}. Acepta el formato antiguo {nombre: pid}."""
    return {k: (v if isinstance(v, dict) else {"pid": int(v), "creado": None}) for k, v in _leer(PROCESOS).items()}


def estado() -> dict:
    """{'terreno', 'central', 'activa', 'sana', 'parcial', 'caidos', 'control', 'procesos'}.

    activa: la corrida sigue (al menos un proceso late) · sana: laten los dos · parcial: uno se cayó (se informa cuál y
    por qué, y la app ofrece reanudar). Antes una corrida con el terreno caído se veía «activa» sin avisar nada."""
    t, c = _leer(C.DIR_VIVO / "terreno.json"), _leer(C.DIR_VIVO / "central.json")
    t["vivo"], c["vivo"] = _vivo(t) and not t.get("detenido"), _vivo(c)
    activa = t["vivo"] or c["vivo"]
    caidos = [n for n, e in (("terreno", t), ("central", c)) if activa and not e["vivo"] and not e.get("detenido")]
    return {"terreno": t, "central": c, "activa": activa, "sana": t["vivo"] and c["vivo"], "parcial": bool(caidos),
            "caidos": {n: cola_log(n) for n in caidos}, "control": control(), "procesos": _procesos()}


def _matar(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.kill(pid, 15)
        except OSError:
            pass


def detener(esperar_s: float = 6.0) -> None:
    """Pide a los procesos que terminen (control.json) y, si no lo hacen a tiempo, los cierra."""
    if not C.DIR_VIVO.exists():
        return
    cambiar(detener=True)
    t0 = time.time()
    while time.time() - t0 < esperar_s and estado()["activa"]:
        time.sleep(0.5)
        if not _vivo(_leer(C.DIR_VIVO / "central.json")) and _leer(C.DIR_VIVO / "terreno.json").get("detenido"):
            break
    for p in _procesos().values():
        if proceso.es_el_mismo(p["pid"], p.get("creado")):   # nunca un PID que el sistema ya reasignó a otro programa
            _matar(int(p["pid"]))
    for f in ("terreno.json", "central.json"):
        d = _leer(C.DIR_VIVO / f)
        if d:
            _escribir(C.DIR_VIVO / f, d | {"t_real": 0, "detenido": True})


def cambiar_fase(fase: str) -> bool:
    """Guarda la fase de despliegue de la red (config.FASES) para la app y las próximas corridas. Detiene la
    simulación en vivo si está corriendo, porque sus procesos usan la red de la fase anterior. True si cambió."""
    if fase not in C.FASES:
        raise ValueError(f"fase desconocida: {fase} (fases: {', '.join(C.FASES)})")
    if not (C.GEO / f"red_{fase}.json").exists():
        raise FileNotFoundError(f"falta la red planificada: python -m herramientas.planificar_red --fase {fase}")
    if fase == C.FASE_RED and C._fase_guardada() == fase:
        return False
    if estado()["activa"]:
        detener()
    archivos.escribir_json_atomico(C.FASE_ARCHIVO, {"fase": fase, "cambiada": datetime.now(timezone.utc).isoformat(
        timespec="seconds")})
    return True


def iniciar(situacion: str = "tormenta", factor: float = 60, horas: float = 48, salida=None, padre: int | None = None,
            modo: str = "escenario", evento: str | None = None, terreno: dict | None = None,
            pausar_hitos: bool = False) -> dict:
    """Corrida nueva: detiene la anterior, limpia datos/vivo y lo de corridas anteriores en la base, y lanza los dos
    procesos. modo: «escenario» (situación elegida, desde ahora), «real» (1:1: hora real y lluvia de CEAZA-Met, a ×1)
    o «catastrofe» (lluvia real del evento, desde su fecha). `salida`: archivo para sus mensajes."""
    with _candado():
        return _iniciar(situacion, factor, horas, salida, padre, modo, evento, terreno, pausar_hitos)


CANDADO = C.DATOS / "vivo_iniciando.lock"     # fuera de DIR_VIVO, que se borra al iniciar
CANDADO_VENCE_S = 120


class _candado:
    """Evita que dos sesiones de la app (o la app y el lanzador) inicien una corrida a la vez."""

    def __enter__(self):
        CANDADO.parent.mkdir(parents=True, exist_ok=True)
        try:
            if time.time() - CANDADO.stat().st_mtime > CANDADO_VENCE_S:
                CANDADO.unlink()                 # quedó de un inicio que se cortó a medias
        except OSError:
            pass
        try:
            os.close(os.open(CANDADO, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            raise RuntimeError("ya se está iniciando una corrida (otra pestaña o el lanzador); espera unos segundos")
        return self

    def __exit__(self, *_):
        try:
            CANDADO.unlink()
        except OSError:
            pass


def _lanzar(nombre: str, args: list[str], extra: dict, salida=None) -> dict:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", EDGE_MODELOS=str(C.MODELOS)) | extra
    log = salida or open(C.DIR_VIVO / f"{nombre}.log", "a", encoding="utf-8")
    p = subprocess.Popen([sys.executable, *args], cwd=C.RAIZ, env=env, stdout=log, stderr=subprocess.STDOUT,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if salida is None else 0)
    if salida is None:
        log.close()                              # el proceso hijo tiene su propia copia
    return {"pid": p.pid, "creado": proceso.creado(p.pid), "args": args, "extra": extra}


def reanudar() -> str:
    """Recupera una corrida a la que se le cayó un proceso. La central se relanza sola (es incremental: sigue desde
    lo que hay en la base). El terreno no puede retomar a mitad de escenario, así que se reinicia la corrida con los
    mismos parámetros. Devuelve qué se hizo."""
    e = estado()
    procs = _procesos()
    if "central" in e["caidos"] and "terreno" not in e["caidos"] and procs.get("central", {}).get("args"):
        with _candado():
            procs["central"] = _lanzar("central", procs["central"]["args"], procs["central"].get("extra", {}))
            _escribir(PROCESOS, procs)
        return "central relanzada"
    c = e["control"]
    iniciar(c.get("situacion", "tormenta"), float(c.get("factor", 60)), modo=c.get("modo", "escenario"),
            evento=c.get("evento"), terreno=c.get("terreno"), pausar_hitos=c.get("pausar_hitos", False))
    return "corrida reiniciada con los mismos parámetros"


def _iniciar(situacion, factor, horas, salida, padre, modo, evento, terreno, pausar_hitos) -> dict:
    from simulacion import terreno as TE
    detener()
    desde = inicio_vivo(modo, evento)
    if modo == "real":
        factor, horas = 1.0, max(horas, 72)
    elif modo == "catastrofe":
        from simulacion import catastrofes
        e = catastrofes.evento(evento)
        horas = (e["fin_ts"] - e["inicio_ts"]) / pd.Timedelta(hours=1)
    borrar_vivo(limite_borrado())
    for _ in range(10):                  # en Windows un archivo recién cerrado puede seguir tomado unos instantes
        shutil.rmtree(C.DIR_VIVO, ignore_errors=True)
        if not (C.DIR_VIVO / "cola_central").exists():
            break
        time.sleep(0.5)
    else:
        raise RuntimeError(f"no se pudo limpiar {C.DIR_VIVO}: cierra los procesos de la corrida anterior")
    C.DIR_VIVO.mkdir(parents=True, exist_ok=True)
    _escribir(CONTROL, {"pausa": False, "factor": factor, "apagados": [], "sin_enlace": False, "detener": False,
                        "situacion": situacion, "inicio": desde.isoformat(), "modo": modo, "evento": evento,
                        "terreno": TE.normalizar(terreno), "pausar_hitos": bool(pausar_hitos),
                        # los procesos terminan solos si se cierra quien los lanzó (comun/proceso.py)
                        "padre": os.getpid() if padre is None else padre})
    seq = _seq_siguiente(desde)
    procs = {}
    for nombre, args, extra in (
            ("terreno", ["-m", "simulacion.en_vivo", "--inicio", desde.isoformat(), "--situacion", situacion,
                         "--factor", str(factor), "--horas", str(horas), "--modo", modo, "--evento", evento or "",
                         "--seq", ",".join(f"{k}:{v}" for k, v in seq.items())], {"EDGE_DATOS": str(C.DIR_VIVO)}),
            ("central", ["-m", "central.pipeline", "vivo", "--desde", desde.isoformat(), "--cada", "10"], {})):
        procs[nombre] = _lanzar(nombre, args, extra, salida)
    _escribir(PROCESOS, procs)
    return {"inicio": desde.isoformat(), "situacion": situacion, "factor": factor, "modo": modo, "evento": evento,
            "pids": {k: v["pid"] for k, v in procs.items()}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    i = sub.add_parser("iniciar")
    from simulacion.escenario import SITUACIONES
    i.add_argument("--situacion", choices=list(SITUACIONES), default="tormenta")
    i.add_argument("--factor", type=float, default=60)
    i.add_argument("--horas", type=float, default=48)
    i.add_argument("--modo", choices=["escenario", "real", "catastrofe"], default="escenario")
    i.add_argument("--evento", default=None, help="modo catastrofe: id de simulacion/catastrofes.json")
    i.add_argument("--suelo", default="normal")
    i.add_argument("--isoterma", default="normal")
    i.add_argument("--cauce", default="limpio")
    i.add_argument("--pausar-hitos", action="store_true")
    sub.add_parser("estado")
    sub.add_parser("detener")
    fz = sub.add_parser("fase")
    fz.add_argument("fase", choices=list(C.FASES))
    a = ap.parse_args()
    if a.orden == "iniciar":
        # desde la consola (o un servidor) la corrida sigue hasta «detener»: padre 0 = no depende de este comando
        print(json.dumps(iniciar(a.situacion, a.factor, a.horas, padre=0, modo=a.modo, evento=a.evento,
                                 terreno={"suelo": a.suelo, "isoterma": a.isoterma, "cauce": a.cauce},
                                 pausar_hitos=a.pausar_hitos), ensure_ascii=False, indent=1, default=str))
    elif a.orden == "detener":
        detener()
        print("detenida")
    elif a.orden == "fase":
        print(f"fase {a.fase}: " + ("guardada (la simulación se detuvo si corría)" if cambiar_fase(a.fase) else "sin cambios"))
    else:
        e = estado()
        print(json.dumps({k: e[k] for k in ("activa", "sana", "parcial", "caidos", "control", "procesos")} |
                         {"terreno": {k: e["terreno"].get(k) for k in ("vivo", "t_virtual", "progreso", "situacion", "modo", "evento",
                                                                "terreno_texto", "clima_error", "hitos_alcanzados",
                                                                "aluviones", "info")},
                          "central": {k: e["central"].get(k) for k in ("vivo", "ciclo", "ultimo")}},
                         ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
