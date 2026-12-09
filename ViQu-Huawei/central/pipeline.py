"""Orquestador liviano de la central (en lugar de Airflow, §7). Todo queda en PostgreSQL (la única base).

  python -m central.pipeline historia        # análisis histórico + simulación (escenario + tormentas reales + lotes) → base → Silver/Gold → modelo
  python -m central.pipeline procesar        # carga el Bronze local (p. ej. tras simulacion.lanzar) → Silver/Gold
  python -m central.pipeline vivo --cada 300 # Silver/Gold + predicción cada 5 min (lo que llega por POST /central/bronze)
  python -m central.pipeline vivo --desde 2027-02-15 --cada 10
                                             # corrida en vivo (simulacion/control.py): solo recalcula desde ese instante

La carpeta de datos se elige con EDGE_DATOS y la de modelos con EDGE_MODELOS; la base, con EDGE_DB_URL o
credenciales.json.
"""
import argparse
import json
import shutil
import time

import config as C
from comun import almacen, archivos, proceso


def etapa(nombre, fn, *a, **k):
    t = time.time()
    print(f"▶ {nombre}…", flush=True)
    r = fn(*a, **k)
    resumen = json.dumps(r, ensure_ascii=False, default=str) if isinstance(r, dict) and len(str(r)) < 300 else ""
    print(f"  ✓ {nombre} ({time.time() - t:.1f} s) {resumen}", flush=True)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["historia", "procesar", "vivo"])
    ap.add_argument("--inicio", default="2000-04-15")   # la historia simulada va en 2000: las corridas en vivo usan fechas reales
    ap.add_argument("--dias", type=int, default=180)
    ap.add_argument("--cada", type=int, default=300)
    ap.add_argument("--sin-modelo", action="store_true")
    ap.add_argument("--forzar-modelo", action="store_true",
                    help="dejar vigente la versión nueva aunque empeore frente a la actual (queda registrado)")
    ap.add_argument("--desde", help="modo vivo: recalcula Silver/Gold solo desde este instante (corrida en vivo)")
    a = ap.parse_args()
    if not almacen.disponible():
        raise SystemExit(f"PostgreSQL no disponible: {almacen.PG.error}")
    from central import carga
    print(f"Datos: {C.DATOS} · base {almacen.estado_motor()['url']} · migraciones nuevas: {carga.preparar_base() or 'ninguna'}")

    from central.silver import construir_silver
    from central.gold import construir_gold

    if a.modo == "historia":
        from simulacion import escenario, lote
        from central.modelo import entrenar_y_predecir
        for p in (C.BRONZE, C.CUARENTENA):
            shutil.rmtree(p, ignore_errors=True)
            p.mkdir(parents=True)
        from central import historico
        if historico.disponible():                   # tormentas reales, frecuencia y umbrales (fuera de línea)
            etapa("Análisis histórico de la lluvia (CEAZA-Met)", historico.analizar)
        esc = etapa("Escenario físico (verdad de terreno)", escenario.generar, a.inicio, a.dias)
        etapa("CSV de escenario por nodo (para el firmware)", lambda: {k: str(v) for k, v in escenario.guardar(esc).items()})
        etapa("Simulación por lotes (lógica del nodo + malla + gateway)", lote.simular, esc)
        carga.vaciar_simulacion()
        etapa("Entrega a la central (Bronze del gateway → base)", lambda: {"tramas": carga.cargar_bronze(),
                                                                          "alertas": carga.cargar_alertas()})
        etapa("Silver: validación, deduplicación, Kalman", construir_silver)
        etapa("Gold: ventanas, alertas, eventos, red", construir_gold)
        if not a.sin_modelo:
            etapa("Modelo de predicción 15–120 min (nivel + alerta roja) con SHAP", lambda: entrenar_y_predecir(forzar=a.forzar_modelo) and None)
        from simulacion.control import marcar_fin_historia
        marcar_fin_historia(almacen.consultar("SELECT MAX(ts) AS u FROM bronze_trama")["u"].iloc[0])
    elif a.modo == "procesar":
        etapa("Entrega a la central (Bronze del gateway → base)", lambda: {"tramas": carga.cargar_bronze()})
        etapa("Silver: validación, deduplicación, Kalman", construir_silver)
        etapa("Gold: ventanas, alertas, eventos, red", construir_gold)
    else:
        vivo(a.cada, a.desde)
    print("Listo. Panel: streamlit run visualizacion/app.py · API: uvicorn central.api:app")


def vivo(cada: float, desde: str | None) -> None:
    """Ciclo de la central en operación. Con `desde` (corrida en vivo) también carga el registro firmado de alertas del
    gateway simulado y publica su estado en datos/vivo/central.json, que lee la app."""
    import pandas as pd
    from central import carga
    from central.gold import construir_gold
    from central.modelo import predicciones_vigentes
    from central.silver import construir_silver
    d = pd.Timestamp(desde) if desde else None
    alertas = C.DIR_VIVO / "alertas_en_vivo.jsonl"
    est = {"ciclo": 0, "desde": desde, "ultimo": None, "error": None, "tiempos_s": {}, "bronze_vivo": 0}
    previo = None

    def publicar():
        if d is None:
            return
        # escritura atómica que aguanta lectores concurrentes (comun/archivos.py); si falla, se pierde solo este latido
        archivos.escribir_json_atomico(C.DIR_VIVO / "central.json", est | {"t_real": time.time()})

    while True:
        if d is not None:
            ctrl = archivos.leer_json(C.DIR_VIVO / "control.json")
            if ctrl and (ctrl.get("detener") or not proceso.vivo(ctrl.get("padre"))):
                break
        try:
            n = almacen.consultar("SELECT COUNT(*) AS n, MAX(ts) AS u FROM bronze_trama" + (" WHERE ts >= ?" if d is not None else ""),
                                  [d] if d is not None else []).iloc[0]
            est["bronze_vivo"], est["ultimo_bronze"] = int(n["n"]), n["u"]
            if d is not None and alertas.exists():
                est["alertas_cargadas"] = carga.cargar_alertas(alertas)
            if d is not None and int(n["n"]) == 0:              # la corrida recién parte: aún no llega ninguna trama
                est["esperando"] = "esperando las primeras tramas del gateway"
            elif (int(n["n"]), str(n["u"])) != previo:          # solo si llegó algo nuevo
                est.pop("esperando", None)
                for nombre, fn in (("silver", construir_silver), ("gold", construir_gold),
                                   ("prediccion", predicciones_vigentes)):
                    t = time.time()
                    est[nombre] = fn(d) if d is not None else fn()
                    est["tiempos_s"][nombre] = round(time.time() - t, 2)
                previo = (int(n["n"]), str(n["u"]))
                est["ciclo"] += 1
                est["ultimo"] = time.time()
            est["error"] = None
        except Exception as e:                                  # noqa: BLE001 — se informa y se reintenta
            est["error"] = f"{type(e).__name__}: {e}"
            print("✗", est["error"], flush=True)
        publicar()
        fin = time.time() + cada
        while time.time() < fin:                                # latido para la app mientras espera
            time.sleep(min(2.0, max(fin - time.time(), 0)))
            publicar()


if __name__ == "__main__":
    main()
