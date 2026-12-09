"""Registro auditable de versiones del modelo: cada entrenamiento queda guardado, firmado y comparable con los anteriores.

  datos/modelos/                       la versión VIGENTE (los mismos archivos de siempre: metricas.json y modelo_*.pkl)
  datos/modelos/versiones/<id>/        cada versión: .pkl, metricas.json, tablas Gold (Parquet) y manifiesto.json
  datos/modelos/vigente.json           {"id": <versión en uso>}
  datos/modelos/registro.jsonl         bitácora encadenada con HMAC (comun/auditoria.py, clave propia «edgeiot-modelos»):
                                       entrenamiento, promoción, retención, vuelta atrás y reproducción

Puerta de regresión: una versión nueva solo reemplaza a la vigente si ninguna métrica clave empeora más que
config.MODELO_REGRESION (precisión y detección de la alerta roja, PR-AUC y NSE en eventos, por horizonte). Si empeora,
queda «candidata» y no cambia nada de lo que usa la app; se puede promover a mano con `--forzar` (queda registrado).

Manifiesto de cada versión: SHA-256 de cada archivo, commit de git, versiones de Python y de las librerías, huella de
los datos históricos, hash de la configuración que define el modelo (variables, hiperparámetros, horizontes, umbrales)
y huella de las predicciones fuera de pliegue (para comprobar que se puede reproducir).

  python -m central.registro_modelos versiones
  python -m central.registro_modelos verificar
  python -m central.registro_modelos promover <id> [--forzar]     # también sirve para volver a una versión anterior
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import config as C
from comun import auditoria

ARCHIVOS = ["metricas.json", *[f"modelo_{m}min.pkl" for m in C.HORIZONTES_MIN]]
TABLAS = ["gold_predicciones", "gold_predicciones_hist", "gold_shap_global", "gold_validacion_alertas",
          "gold_metricas_modelo"]


def _dir() -> Path:
    return C.MODELOS / "versiones"


def _registro_p() -> Path:
    return C.MODELOS / "registro.jsonl"


def _vigente_p() -> Path:
    return C.MODELOS / "vigente.json"


def clave() -> bytes:
    """Clave propia del registro de modelos, derivada de la maestra (no se confunde con la cadena de alertas)."""
    return hmac.new(bytes.fromhex(C.CLAVE_MAESTRA_HEX), b"edgeiot-modelos", hashlib.sha256).digest()


def _bitacora(evento: str, **datos) -> dict:
    return auditoria.RegistroFirmado(_registro_p(), clave()).agregar(
        {"evento": evento, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), **datos})


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _git() -> str | None:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=C.RAIZ, capture_output=True, text=True, timeout=10)
        sucio = subprocess.run(["git", "status", "--porcelain", "--", "central", "config.py", "simulacion"],
                               cwd=C.RAIZ, capture_output=True, text=True, timeout=10).stdout.strip()
        return r.stdout.strip() + ("+cambios sin commit" if sucio else "") if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _librerias() -> dict:
    out = {"python": platform.python_version()}
    for mod in ("numpy", "pandas", "sklearn", "xgboost", "shap"):
        try:
            out[mod] = __import__(mod).__version__
        except ImportError:
            out[mod] = None
    return out


def huella_config() -> str:
    """Hash de todo lo que define el modelo además de los datos: si cambia, el modelo ya no es el mismo."""
    from central import modelo as M
    mod = M.nuevo_modelo()
    cfg = {"features": M.FEATURES, "hiperparametros": {k: v for k, v in sorted(mod.get_params().items())
                                                       if isinstance(v, (int, float, str, bool, type(None)))},
           "horizontes": list(C.HORIZONTES_MIN), "alerta": C.ALERTA, "umbral_regional": C.UMBRAL_REGIONAL,
           "motor": M.MOTOR_ML}
    return hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()


def huella_predicciones(hist: pd.DataFrame) -> str:
    """Huella de las predicciones fuera de pliegue (redondeadas a 0,01 cm): dos entrenamientos reproducibles la
    comparten."""
    d = hist.sort_values(["horizonte_min", "node_id", "ts"])[["horizonte_min", "node_id", "nivel_pred_cm"]]
    d = d.assign(nivel_pred_cm=d["nivel_pred_cm"].round(2))
    return hashlib.sha256(pd.util.hash_pandas_object(d, index=False).values.tobytes()).hexdigest()


# --------------------------------------------------------------------------------------------- comparación
def resumen(meta: dict) -> dict:
    """Las métricas que vigila la puerta de regresión, por horizonte."""
    out = {}
    for h, r in meta.get("metricas", {}).items():
        a = r.get("alerta_rojo", {}).get("modelo", {})
        out[h] = {"precision": a.get("precision"), "deteccion": a.get("deteccion_POD"), "pr_auc": a.get("pr_auc"),
                  "nse_eventos": r.get("modelo_eventos", {}).get("NSE")}
    return out


def regresiones(nueva: dict, vigente: dict | None) -> list[str]:
    """Métricas que empeoran más que la tolerancia (lista vacía = puede reemplazar a la vigente)."""
    if not vigente:
        return []
    tol = C.MODELO_REGRESION["tolerancia"]
    rn, rv = resumen(nueva), resumen(vigente)
    out = []
    for h, mv in rv.items():
        for k, v in mv.items():
            n = rn.get(h, {}).get(k)
            if v is None or n is None:
                continue
            if n < v - tol:
                out.append(f"{h} {k}: {v:.3f} → {n:.3f}")
    return out


# --------------------------------------------------------------------------------------------- versiones
def vigente_id() -> str | None:
    try:
        return json.loads(_vigente_p().read_text(encoding="utf-8")).get("id")
    except (OSError, ValueError):
        return None


def versiones() -> list[dict]:
    """Manifiestos de todas las versiones, de la más nueva a la más antigua, con su estado."""
    vid = vigente_id()
    out = []
    for d in sorted(_dir().glob("*/manifiesto.json"), reverse=True):
        m = json.loads(d.read_text(encoding="utf-8"))
        m["estado"] = "vigente" if m["id"] == vid else m.get("estado", "retirada")
        out.append(m)
    return out


def metricas_de(vid: str) -> dict:
    return json.loads((_dir() / vid / "metricas.json").read_text(encoding="utf-8"))


def archivar(origen: Path, meta: dict, tablas: dict[str, pd.DataFrame] | None, estado: str,
             pred_huella: str | None = None) -> str:
    """Copia una versión (archivos en `origen`) a versiones/<id>/ con su manifiesto. Devuelve el id."""
    hashes = {a: sha256(origen / a) for a in ARCHIVOS if (origen / a).exists()}
    base = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()[:8]
    ent = pd.Timestamp(meta.get("entrenado") or pd.Timestamp.now(tz="UTC")).strftime("%Y%m%dT%H%M%SZ")
    vid = f"{ent}-{base}"
    dest = _dir() / vid
    dest.mkdir(parents=True, exist_ok=True)
    for a in hashes:
        shutil.copy2(origen / a, dest / a)
    for nombre, df in (tablas or {}).items():
        (dest / "tablas").mkdir(exist_ok=True)
        df.to_parquet(dest / "tablas" / f"{nombre}.parquet", index=False)
    man = {"id": vid, "entrenado": meta.get("entrenado"), "estado": estado, "sha256": hashes,
           "git": _git(), "librerias": _librerias(), "huella_datos": meta.get("huella_datos"),
           "huella_config": huella_config(), "huella_predicciones": pred_huella, "resumen": resumen(meta),
           "experimental": meta.get("experimental"), "archivado": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (dest / "manifiesto.json").write_text(json.dumps(man, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return vid


def _marcar(vid: str, estado: str):
    p = _dir() / vid / "manifiesto.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    m["estado"] = estado
    p.write_text(json.dumps(m, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def poner_vigente(vid: str, motivo: str, forzar: bool = False) -> dict:
    """Copia la versión a datos/modelos/ (lo que usa la app y la simulación), escribe sus tablas Gold y lo registra."""
    from comun import almacen
    d = _dir() / vid
    m = json.loads((d / "manifiesto.json").read_text(encoding="utf-8"))
    for a, h in m["sha256"].items():                          # integridad antes de usarla
        if sha256(d / a) != h:
            raise RuntimeError(f"la versión {vid} está alterada: {a} no coincide con su SHA-256")
    anterior = vigente_id()
    for a in m["sha256"]:
        shutil.copy2(d / a, C.MODELOS / a)
    for t in TABLAS:
        p = d / "tablas" / f"{t}.parquet"
        if p.exists():
            almacen.escribir(t, pd.read_parquet(p))
    _vigente_p().write_text(json.dumps({"id": vid}), encoding="utf-8")
    if anterior and anterior != vid and (_dir() / anterior).exists():
        _marcar(anterior, "retirada")
    _marcar(vid, "vigente")
    return _bitacora("promocion", version=vid, anterior=anterior, motivo=motivo, forzada=forzar)


def registrar_entrenamiento(staging: Path, meta: dict, tablas: dict[str, pd.DataFrame], forzar: bool = False) -> dict:
    """Después de entrenar en `staging`: archiva la versión y la promueve si pasa la puerta de regresión.
    Devuelve {"id", "promovida", "regresiones"}."""
    asegurar_inicial()
    pred_h = huella_predicciones(tablas["gold_predicciones_hist"]) if "gold_predicciones_hist" in tablas else None
    vid_ant = vigente_id()
    vig_meta = metricas_de(vid_ant) if vid_ant else None
    regs = regresiones(meta, vig_meta)
    promover = forzar or not regs
    vid = archivar(staging, meta, tablas, "candidata", pred_h)
    _bitacora("entrenamiento", version=vid, huella_datos=meta.get("huella_datos"), huella_predicciones=pred_h,
              regresiones=regs)
    if promover:
        poner_vigente(vid, "sin regresiones frente a la vigente" if not regs else "forzada pese a: " + "; ".join(regs),
                      forzar=bool(regs))
    else:
        _bitacora("retenida", version=vid, vigente=vid_ant, regresiones=regs)
    return {"id": vid, "promovida": promover, "regresiones": regs}


def asegurar_inicial():
    """Primera vez: archiva el modelo que ya está en datos/modelos/ como versión inicial vigente."""
    if vigente_id() or not (C.MODELOS / "metricas.json").exists():
        return
    meta = json.loads((C.MODELOS / "metricas.json").read_text(encoding="utf-8"))
    tablas = {}
    try:
        from comun import almacen
        tablas = {t: almacen.consultar(f"SELECT * FROM {t}") for t in TABLAS if t in almacen.tablas()}
    except Exception:                                            # noqa: BLE001 — sin base: solo los archivos
        pass
    pred_h = huella_predicciones(tablas["gold_predicciones_hist"]) if "gold_predicciones_hist" in tablas else None
    vid = archivar(C.MODELOS, meta, tablas, "vigente", pred_h)
    _vigente_p().write_text(json.dumps({"id": vid}), encoding="utf-8")
    _bitacora("version_inicial", version=vid, nota="modelo existente antes del registro de versiones")


def verificar() -> dict:
    """Cadena de la bitácora + integridad (SHA-256) de cada versión archivada y de la vigente."""
    r = auditoria.verificar(_registro_p(), clave()) if _registro_p().exists() else {"ok": True, "lineas": 0, "error": None}
    malas = []
    for m in versiones():
        for a, h in m["sha256"].items():
            if sha256(_dir() / m["id"] / a) != h:
                malas.append(f"{m['id']}/{a}")
    vid = vigente_id()
    if vid:
        m = json.loads((_dir() / vid / "manifiesto.json").read_text(encoding="utf-8"))
        malas += [f"vigente/{a}" for a, h in m["sha256"].items() if (C.MODELOS / a).exists() and sha256(C.MODELOS / a) != h]
    return {"cadena": r, "archivos_alterados": malas, "ok": r["ok"] and not malas}


def bitacora() -> list[dict]:
    try:
        return [json.loads(x) for x in _registro_p().read_text(encoding="utf-8").splitlines() if x.strip()]
    except OSError:
        return []


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("versiones")
    sub.add_parser("verificar")
    p = sub.add_parser("promover")
    p.add_argument("id")
    p.add_argument("--forzar", action="store_true")
    a = ap.parse_args()
    if a.orden == "versiones":
        asegurar_inicial()
        for m in versiones():
            r = " · ".join(f"{h}: prec {x['precision']:.1%} det {x['deteccion']:.1%}" for h, x in m["resumen"].items()
                           if x.get("precision") is not None)
            print(f"{m['id']}  {m['estado']:<9}  {r}")
    elif a.orden == "verificar":
        r = verificar()
        print(("OK" if r["ok"] else "FALLA") + f" · bitácora: {r['cadena']['lineas']} líneas"
              + (f" · {r['cadena']['error']}" if r["cadena"]["error"] else "")
              + (f" · alterados: {', '.join(r['archivos_alterados'])}" if r["archivos_alterados"] else ""))
        raise SystemExit(0 if r["ok"] else 1)
    else:
        vig = vigente_id()
        regs = regresiones(metricas_de(a.id), metricas_de(vig) if vig else None)
        if regs and not a.forzar:
            raise SystemExit("Empeora frente a la vigente: " + "; ".join(regs) + ". Usa --forzar para promoverla igual.")
        print(poner_vigente(a.id, "promoción manual" + (" forzada" if regs else ""), forzar=bool(regs)))


if __name__ == "__main__":
    main()
