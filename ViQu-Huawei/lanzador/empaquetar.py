"""Arma paquete/: la historia procesada (copia de la base viqu) y el modelo YA ENTRENADO, para que la app se
instale en cualquier equipo sin volver a entrenar (lanzador/instalar.py lo carga).

  python -m lanzador.empaquetar      # después de entrenar (central.pipeline historia) y antes del commit

Qué deja en paquete/:
  base/viqu.sql.gz.NNN copia de la base (pg_dump en SQL plano, comprimido con gzip) en partes de < 45 MB
                             (GitHub rechaza archivos de más de 100 MB y advierte desde 50 MB). SQL plano y no el
                             formato propio de pg_dump: así se carga con psycopg en Windows y Linux, sin pg_restore y
                             con cualquier versión del servidor. Sin las filas de gold_predicciones_hist (solo se
                             escribe al entrenar; ninguna vista la lee).
  modelos/                   metricas.json (con la huella de la información histórica) y modelo_{15,30,60,120}min.pkl
  datos/                     archivos de datos/ que la app lee y no están en la base (fin de la historia, tormentas)
  manifiesto.json            fecha, huella, partes y sha256 para verificar al instalar

Detiene la simulación en vivo y quita sus corridas (no son parte de la historia de entrenamiento).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

PAQUETE = RAIZ / "paquete"
PARTE = 45 * 1024 * 1024
DATOS_APP = ["limite_historia.json", "escenarios/historicas.json", "escenarios/tormentas.json",
             "escenarios/aluviones.json", "escenarios/vs_documentados.json"]
SIN_FILAS = ["gold_predicciones_hist"]


def main() -> int:
    import config as C
    from central.modelo import estado_modelo, huella_datos
    from comun import almacen
    from lanzador.instalar import bin_postgres, leer_cred

    if not almacen.disponible():
        raise SystemExit(f"PostgreSQL no disponible: {almacen.PG.error}")
    # el paquete lleva solo la historia de entrenamiento: se detiene la simulación y se quitan las corridas en vivo
    # (fechas reales, después de la historia), y la historia va en fechas antiguas (herramientas/mover_historia.py)
    from herramientas import mover_historia
    from simulacion import control
    control.detener()
    mover_historia.mover()
    control.borrar_vivo(control.limite_borrado())
    meta_p = C.MODELOS / "metricas.json"
    if not meta_p.exists():
        raise SystemExit("No hay modelo entrenado en datos/modelos: corre antes python -m central.pipeline historia")
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    huella = huella_datos()
    if "huella_datos" not in meta:                     # modelo entrenado antes de que existiera la huella
        meta["huella_datos"] = huella
        meta.setdefault("entrenado", datetime.fromtimestamp(meta_p.stat().st_mtime, timezone.utc)
                        .isoformat(timespec="seconds"))
        meta_p.write_text(json.dumps(meta, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
        print("· metricas.json no tenía huella: se registra la de la base actual (con la que se entrenó)")
    e = estado_modelo()
    if not e["al_dia"]:
        raise SystemExit("El modelo no está al día con la información histórica (" + "; ".join(e["cambios"]) +
                         "): reentrena antes de empaquetar.")

    pg = leer_cred().get("postgres", {})
    url = os.environ.get("EDGE_DB_URL") or pg["url"]
    u = urlsplit(url)
    binarios = bin_postgres(pg.get("servicio"))
    if not binarios:
        raise SystemExit("No se encontró pg_dump")
    shutil.rmtree(PAQUETE, ignore_errors=True)
    (PAQUETE / "base").mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        dump = Path(tmp) / "viqu.sql"
        print("▶ Copia de la base (pg_dump, SQL plano)…", flush=True)
        args = [str(binarios / ("pg_dump.exe" if os.name == "nt" else "pg_dump")), "-h", u.hostname or "127.0.0.1",
                "-p", str(u.port or 5432), "-U", u.username, "-d", u.path.lstrip("/"), "-Fp", "--encoding=UTF8",
                "--no-owner", "--no-privileges", "-f", str(dump)]
        for t in SIN_FILAS:
            args += ["--exclude-table-data", t]
        subprocess.run(args, check=True, env=dict(os.environ, PGPASSWORD=u.password or ""))
        print("▶ Compresión (gzip)…", flush=True)
        comprimido = Path(tmp) / "viqu.sql.gz"
        with open(dump, "rb") as f, gzip.GzipFile(comprimido, "wb", compresslevel=9, mtime=0) as g:
            shutil.copyfileobj(f, g, 1 << 20)
        datos = comprimido.read_bytes()
    partes = []
    for i in range(0, len(datos), PARTE):
        p = PAQUETE / "base" / f"viqu.sql.gz.{i // PARTE + 1:03d}"
        p.write_bytes(datos[i:i + PARTE])
        partes.append(p.name)

    (PAQUETE / "modelos").mkdir()
    for p in [meta_p] + [C.MODELOS / f"modelo_{m}min.pkl" for m in C.HORIZONTES_MIN]:
        shutil.copy2(p, PAQUETE / "modelos" / p.name)
    from central import registro_modelos as RM                # la versión vigente del registro auditable
    RM.asegurar_inicial()
    vid = RM.vigente_id()
    if vid and (RM._dir() / vid / "manifiesto.json").exists():
        shutil.copy2(RM._dir() / vid / "manifiesto.json", PAQUETE / "modelos" / "manifiesto_version.json")
    for rel in DATOS_APP:
        if (C.DATOS / rel).exists():
            (PAQUETE / "datos" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(C.DATOS / rel, PAQUETE / "datos" / rel)

    m = {"creado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "base": {"partes": partes, "sha256": hashlib.sha256(datos).hexdigest(), "mb": round(len(datos) / 2**20, 1),
                  "sin_filas": SIN_FILAS, "formato": "sql.gz"},
         "modelo": {"entrenado": meta.get("entrenado"), "horizontes_min": meta.get("horizontes_min"),
                    "motor_ml": meta.get("motor_ml"), "version": vid,
                    "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in sorted((PAQUETE / "modelos").glob("*.pkl"))}},
         "huella_datos": huella}
    (PAQUETE / "manifiesto.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    total = sum(p.stat().st_size for p in PAQUETE.rglob("*") if p.is_file())
    print(f"✓ paquete/ listo: {len(partes)} partes de la base ({m['base']['mb']} MB), modelo y datos · "
          f"{total / 2**20:.1f} MB en total")
    return 0


if __name__ == "__main__":
    sys.exit(main())
