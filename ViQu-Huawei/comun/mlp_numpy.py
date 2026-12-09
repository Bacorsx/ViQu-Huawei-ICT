"""Perceptrón multicapa en numpy: la referencia portable del modelo de borde (central/modelo_borde.py).

El mismo modelo se exporta en dos formatos:
  - `borde.npz` (este módulo): pesos, normalización, umbrales y nombres de variables. Corre en cualquier CPU, incluso
    en el gateway sin MindSpore ni Ascend, y sirve para verificar que la versión Ascend dé lo mismo;
  - `borde.mindir` (MindSpore): el grafo para MindSpore Lite en Ascend (Orange Pi AIpro / Atlas 200I DK A2) o CPU.
Arquitectura: x normalizado → Dense+ReLU → Dense+ReLU → Dense (una salida por horizonte: Δnivel en cm).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np


class MLP:
    def __init__(self, pesos: list[np.ndarray], sesgos: list[np.ndarray], media: np.ndarray, escala: np.ndarray,
                 features: list[str], horizontes: list[int], umbrales_cm: dict | None = None, meta: dict | None = None):
        self.pesos, self.sesgos = [np.asarray(w, np.float32) for w in pesos], [np.asarray(b, np.float32) for b in sesgos]
        self.media, self.escala = np.asarray(media, np.float32), np.asarray(escala, np.float32)
        self.features, self.horizontes = list(features), [int(h) for h in horizontes]
        self.umbrales_cm = {int(k): float(v) for k, v in (umbrales_cm or {}).items()}
        self.meta = meta or {}

    def normalizar(self, X) -> np.ndarray:
        X = np.nan_to_num(np.asarray(X, np.float32), nan=0.0)
        return (X - self.media) / np.where(self.escala == 0, 1, self.escala)

    def capas(self, Xn: np.ndarray) -> np.ndarray:
        h = Xn
        for i, (w, b) in enumerate(zip(self.pesos, self.sesgos)):
            h = h @ w + b
            if i < len(self.pesos) - 1:
                h = np.maximum(h, 0.0)
        return h

    def predecir(self, X) -> np.ndarray:
        """Δnivel [cm] por horizonte: arreglo (n, len(horizontes))."""
        return self.capas(self.normalizar(np.atleast_2d(X)))

    def gradiente(self, Xn: np.ndarray, salida: int) -> np.ndarray:
        """∂ salida / ∂ x normalizado, exacto (retropropagación por las ReLU). Xn: (n, entradas) → (n, entradas)."""
        activ, h = [Xn], Xn
        for i, (w, b) in enumerate(zip(self.pesos, self.sesgos)):
            h = h @ w + b
            if i < len(self.pesos) - 1:
                h = np.maximum(h, 0.0)
            activ.append(h)
        g = np.zeros((len(Xn), self.pesos[-1].shape[1]), np.float32)
        g[:, salida] = 1.0
        for i in range(len(self.pesos) - 1, -1, -1):
            if i < len(self.pesos) - 1:
                g = g * (activ[i + 1] > 0)
            g = g @ self.pesos[i].T
        return g

    def atribuciones(self, x, salida: int, pasos: int = 32) -> np.ndarray:
        """Gradientes integrados (Sundararajan et al., 2017) en cm de Δnivel, respecto de la condición media de
        entrenamiento (x normalizado = 0). Cumplen la completitud: suman predecir(x) − predecir(media)."""
        xn = self.normalizar(np.atleast_2d(x))[0]
        alfas = (np.arange(pasos, dtype=np.float32) + 0.5) / pasos
        camino = alfas[:, None] * xn[None, :]
        return xn * self.gradiente(camino, salida).mean(0)

    def guardar(self, ruta: Path) -> None:
        import json
        d = {f"W{i}": w for i, w in enumerate(self.pesos)} | {f"b{i}": b for i, b in enumerate(self.sesgos)}
        np.savez(ruta, media=self.media, escala=self.escala, n_capas=len(self.pesos), **d,
                 features=np.array(self.features), horizontes=np.array(self.horizontes),
                 umbrales=np.array([self.umbrales_cm.get(h, np.nan) for h in self.horizontes], np.float32),
                 meta=np.array(json.dumps(self.meta, ensure_ascii=False, default=float)))

    @classmethod
    def cargar(cls, ruta: Path) -> "MLP":
        import json
        z = np.load(ruta, allow_pickle=False)
        n = int(z["n_capas"])
        hs = [int(h) for h in z["horizontes"]]
        return cls([z[f"W{i}"] for i in range(n)], [z[f"b{i}"] for i in range(n)], z["media"], z["escala"],
                   [str(f) for f in z["features"]], hs, dict(zip(hs, z["umbrales"].tolist())), json.loads(str(z["meta"])))
