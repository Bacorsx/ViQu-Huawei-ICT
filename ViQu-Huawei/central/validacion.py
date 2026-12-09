"""Métricas de validación del informe de tesis (§10.1, §10.2 y §15.7) y su comparación con los criterios de referencia.

  Hidrológicas (§10.1)  NSE ≥ 0,75 (Moriasi et al., 2007), KGE ≥ 0,7 (Gupta et al., 2009; criterio del equipo),
                        |PBIAS| < 10 %.
  Alertas (§10.2)       la crecida que se predice es "el nivel a h horas supera el umbral rojo". Matriz de confusión,
                        tasa de falsos negativos < 5 % (lo que más importa: una crecida sin aviso), precisión > 85 % en
                        rojo, ROC-AUC > 0,92 y, como pide §15.7, el área bajo la curva precisión-exhaustividad (PR-AUC)
                        junto a la tasa base de eventos: con eventos raros la ROC-AUC sale alta casi siempre y engaña.

Todo se reporta también para la persistencia (el nivel no cambia), que es la referencia mínima a superar.
Los criterios son referencias metodológicas del informe, no compromisos: "cumple" solo dice si se alcanzan.
"""
from __future__ import annotations

import numpy as np

CRITERIOS = {
    "NSE": (">=", 0.75), "KGE": (">=", 0.70), "PBIAS_abs_pct": ("<", 10.0),
    "tasa_falsos_negativos": ("<", 0.05), "precision": (">=", 0.90), "roc_auc": (">", 0.92), "pr_auc": (">=", 0.50),
}
# precisión ≥ 0,90: meta del equipo (el informe pedía > 0,85; el diagnóstico, ≥ 0,80). PR-AUC ≥ 0,5: criterio del equipo
# (con eventos raros la ROC-AUC sale alta casi siempre; la PR-AUC no).


def kge(y, yhat) -> float:
    """Kling-Gupta: 1 − √((r − 1)² + (α − 1)² + (β − 1)²), con α = σ_sim/σ_obs y β = μ_sim/μ_obs."""
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    if len(y) < 2 or y.std() == 0 or y.mean() == 0:
        return float("nan")
    r = np.corrcoef(y, yhat)[0, 1] if yhat.std() > 0 else 0.0
    return float(1 - np.sqrt((r - 1) ** 2 + (yhat.std() / y.std() - 1) ** 2 + (yhat.mean() / y.mean() - 1) ** 2))


def _auc_roc(y: np.ndarray, s: np.ndarray) -> float:
    """ROC-AUC por rangos (Mann-Whitney), con empates promediados."""
    pos, neg = y.sum(), (~y).sum()
    if pos == 0 or neg == 0:
        return float("nan")
    orden = np.argsort(s, kind="mergesort")
    rangos = np.empty(len(s))
    s_ord = s[orden]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s_ord[j + 1] == s_ord[i]:
            j += 1
        rangos[orden[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return float((rangos[y].sum() - pos * (pos + 1) / 2) / (pos * neg))


def _auc_pr(y: np.ndarray, s: np.ndarray) -> float:
    """Precisión promedio (área bajo la curva precisión-exhaustividad, como sklearn.average_precision_score)."""
    if y.sum() == 0:
        return float("nan")
    orden = np.argsort(-s, kind="mergesort")
    y_ord, s_ord = y[orden], s[orden]
    corte = np.r_[np.where(np.diff(s_ord))[0], len(s_ord) - 1]   # último índice de cada umbral distinto
    tp = np.cumsum(y_ord)[corte]
    fp = (corte + 1) - tp
    precision, recall = tp / (tp + fp), tp / y.sum()
    return float(np.sum(np.diff(np.r_[0.0, recall]) * precision))


def metricas_alerta(nivel_real_futuro, nivel_pred, umbral_cm: float) -> dict:
    """La predicción de nivel como alarma: ¿el nivel futuro supera el umbral? Puntaje = nivel predicho."""
    real = np.asarray(nivel_real_futuro, float) >= umbral_cm
    s = np.asarray(nivel_pred, float)
    return {"umbral_cm": umbral_cm, **metricas_clasificacion(real, s, s >= umbral_cm)}


def metricas_clasificacion(real, puntaje, alarma) -> dict:
    """Matriz de confusión, detección, precisión, ROC-AUC y PR-AUC de una alarma con su puntaje (p. ej. probabilidad)."""
    real, s, alarma = np.asarray(real, bool), np.asarray(puntaje, float), np.asarray(alarma, bool)
    tp, fp = int((alarma & real).sum()), int((alarma & ~real).sum())
    fn, tn = int((~alarma & real).sum()), int((~alarma & ~real).sum())
    div = lambda a, b: a / b if b else float("nan")
    return {"n": len(real), "eventos": tp + fn, "tasa_base": div(tp + fn, len(real)),
            "matriz": {"VP": tp, "FP": fp, "FN": fn, "VN": tn},
            "deteccion_POD": div(tp, tp + fn), "tasa_falsos_negativos": div(fn, tp + fn),
            "precision": div(tp, tp + fp), "falsas_alarmas_FAR": div(fp, tp + fp), "CSI": div(tp, tp + fp + fn),
            "roc_auc": _auc_roc(real, s), "pr_auc": _auc_pr(real, s)}


def _cumple(valor, regla) -> bool | None:
    op, ref = regla
    if valor is None or valor != valor:
        return None
    return bool(valor >= ref if op == ">=" else valor > ref if op == ">" else valor < ref)


def evaluar_criterios(hidro: dict, alerta: dict) -> dict:
    """{criterio: {valor, referencia, cumple}} con las métricas del modelo."""
    valores = {"NSE": hidro.get("NSE"), "KGE": hidro.get("KGE"),
               "PBIAS_abs_pct": abs(hidro["PBIAS_pct"]) if hidro.get("PBIAS_pct") == hidro.get("PBIAS_pct") else None,
               "tasa_falsos_negativos": alerta.get("tasa_falsos_negativos"), "precision": alerta.get("precision"),
               "roc_auc": alerta.get("roc_auc"), "pr_auc": alerta.get("pr_auc")}
    return {k: {"valor": None if v is None or v != v else round(float(v), 4), "referencia": f"{CRITERIOS[k][0]} {CRITERIOS[k][1]}",
                "cumple": _cumple(v, CRITERIOS[k])} for k, v in valores.items()}
