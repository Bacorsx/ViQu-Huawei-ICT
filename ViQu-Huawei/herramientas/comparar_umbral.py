"""Compara la regla del umbral de la alerta roja: F1 (rama ViQu) frente a F-beta con beta = 2 (rama ViQu-Huawei).

Entrena dos veces SIN registrar (no toca el modelo vigente ni datos/modelos/modelo_*.pkl) y escribe
datos/modelos/comparacion_umbral.json, más una tabla en la salida estándar.

    python -m herramientas.comparar_umbral
"""
from __future__ import annotations

import json

import config as C
from central import modelo as M


def correr(beta: float) -> dict:
    antes = C.MODELO_UMBRAL["beta"]
    C.MODELO_UMBRAL["beta"] = beta
    try:
        meta = M.entrenar_y_predecir(verbose=False, registrar=False)
    finally:
        C.MODELO_UMBRAL["beta"] = antes
    out = {}
    for h, r in meta["metricas"].items():
        a = r["alerta_rojo"]["modelo"]
        out[h] = {k: a[k] for k in ("precision", "deteccion_POD", "tasa_falsos_negativos", "CSI", "pr_auc")}
        out[h] |= {"umbral_cm": r["umbral_alerta"], "VP": a["matriz"]["VP"], "FP": a["matriz"]["FP"], "FN": a["matriz"]["FN"]}
    return out


def main():
    res = {"F1 (beta=1)": correr(1.0), "F2 (beta=2)": correr(2.0)}
    (C.MODELOS / "comparacion_umbral.json").write_text(json.dumps(res, indent=1, default=float), "utf-8")
    print(f"{'horizonte':>9} | {'regla':>11} | precisión | detección | FN % | CSI   | FP  | FN")
    for h in res["F1 (beta=1)"]:
        for regla, r in res.items():
            x = r[h]
            print(f"{h:>9} | {regla:>11} | {x['precision']:9.1%} | {x['deteccion_POD']:9.1%} | "
                  f"{100 * x['tasa_falsos_negativos']:4.1f} | {x['CSI']:.3f} | {x['FP']:3d} | {x['FN']}")


if __name__ == "__main__":
    main()
