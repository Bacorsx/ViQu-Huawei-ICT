"""Latencia y equivalencia del modelo de borde en MindSpore (Ascend, GPU o CPU) frente a numpy.

Carga borde.mindir con MindSpore (nn.GraphCell), corre N inferencias en el dispositivo pedido y compara la salida con
la referencia numpy (borde.npz). Es la cifra para el criterio «complejidad técnica con tecnología Huawei» (25 de 100):
milisegundos por inferencia en Ascend, y que el resultado sea el mismo que en el gateway sin NPU.

    python -m herramientas.benchmark_borde                      # dispositivo automático (Ascend si hay)
    python -m herramientas.benchmark_borde --dispositivo CPU
    python -m herramientas.benchmark_borde --dir /ruta/a/borde  # en ModelArts u Orange Pi

Escribe <dir>/benchmark_<dispositivo>.json.
"""
from __future__ import annotations

import argparse
import json
import platform
import time
from pathlib import Path

import numpy as np


def medir(directorio: Path, dispositivo: str | None, n: int = 1000, lote: int = 1) -> dict:
    import mindspore as ms
    from mindspore import nn

    from comun.mlp_numpy import MLP

    if dispositivo:
        ms.set_device(dispositivo) if hasattr(ms, "set_device") else ms.set_context(device_target=dispositivo)
    mlp = MLP.cargar(directorio / "borde.npz")
    red = nn.GraphCell(ms.load(str(directorio / "borde.mindir")))
    rng = np.random.default_rng(0)
    x = (mlp.media + rng.normal(0, 1, (lote, len(mlp.features))) * mlp.escala).astype(np.float32)
    xn = mlp.normalizar(x).astype(np.float32)
    t = ms.Tensor(xn)
    for _ in range(20):                                       # calentamiento (compilación del grafo)
        red(t)
    t0 = time.perf_counter()
    for _ in range(n):
        y = red(t).asnumpy()
    ms_disp = (time.perf_counter() - t0) * 1000 / n
    t0 = time.perf_counter()
    for _ in range(n):
        y_np = mlp.capas(xn)
    ms_np = (time.perf_counter() - t0) * 1000 / n
    disp = ms.get_context("device_target")
    r = {"dispositivo": disp, "mindspore": ms.__version__, "maquina": platform.platform(), "lote": lote,
         "repeticiones": n, "ms_por_inferencia_mindspore": round(ms_disp, 4), "ms_por_inferencia_numpy": round(ms_np, 4),
         "diferencia_max_cm": float(np.abs(y - y_np).max()), "parametros": int(sum(w.size for w in mlp.pesos))}
    (directorio / f"benchmark_{disp.lower()}.json").write_text(json.dumps(r, indent=1), "utf-8")
    return r


def main():
    import config as C
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", type=Path, default=C.HUAWEI["modelo_borde_dir"])
    ap.add_argument("--dispositivo", choices=("Ascend", "GPU", "CPU"))
    ap.add_argument("-n", type=int, default=1000)
    ap.add_argument("--lote", type=int, default=1)
    a = ap.parse_args()
    print(json.dumps(medir(a.dir, a.dispositivo, a.n, a.lote), indent=1))


if __name__ == "__main__":
    main()
