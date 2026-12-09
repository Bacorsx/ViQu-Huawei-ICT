# Entrenar el modelo de borde en Huawei Cloud ModelArts (con los cupones de la competencia)

El objetivo es cumplir el criterio de complejidad técnica (25 de 100): modelo entrenado con **MindSpore** en
**ModelArts** y medido en **Ascend**, sin comprar hardware. Huawei entrega cupones de Huawei Cloud a los equipos
aprobados (en 2023-24: «8-card GPU/NPU por equipo», ModelArts y OBS; ver
`Investigacion/11_Plan_Competencia/PROTOTIPO_Y_FONDOS.md`).

## 1. Qué se sube

| Archivo | Cómo se obtiene | Tamaño |
|---|---|---|
| `borde_entrenamiento.parquet` | `python -m central.modelo_borde --exportar datos/borde_export/borde_entrenamiento.parquet` en el PC (ya generado el 2026-11-19: 149.567 filas, 59 bloques de eventos) | 16 MB |
| `viqu_codigo.zip` | el repositorio es **privado**: subir el código como zip. Desde la raíz del repositorio, con todo en commit: `git archive --format=zip -o viqu_codigo.zip HEAD:ViQu-Huawei`, sin `paquete/`, `frontend/` ni `demo/`. Ya generado el 2026-11-20 en `datos/borde_export/viqu_codigo.zip` (commit `32aaa14`) | 1,2 MB |

El archivo trae solo variables físicas simuladas (nivel, lluvia, vibración), sin datos personales ni claves.

## 2. Pasos en la consola de Huawei Cloud

1. Canjear los cupones en la cuenta del equipo. Elegir la región que indique la competencia; si se puede, **LA-Santiago**
   para los datos.
2. **OBS:** crear un bucket (p. ej. `viqu-competencia`) y subir `borde_entrenamiento.parquet`.
3. **ModelArts → Notebook (DevEnviron):** crear un notebook con una imagen **MindSpore + Ascend**, con el flavor Ascend
   que cubran los cupones (si no hay, MindSpore + CPU).
4. Abrir `herramientas/modelarts/entrenar_borde.ipynb` y correr las celdas en orden:
   - instalar dependencias;
   - copiar el parquet desde OBS;
   - entrenar con MindSpore (`--motor mindspore --datos`);
   - medir la latencia en Ascend (`herramientas/benchmark_borde.py`);
   - copiar `borde.npz`, `borde.mindir`, `metricas.json` y `benchmark_ascend.json` de vuelta a OBS.
5. Bajar esos archivos a `ViQu/datos/modelos/borde/` en el PC y en el gateway.
6. **Apagar el notebook** al terminar, para no gastar los cupones.

## 3. Qué anotar para la presentación

| Cifra | Archivo |
|---|---|
| Latencia por inferencia en Ascend frente a numpy (ms) | `benchmark_ascend.json` |
| Diferencia máxima Ascend ↔ numpy (cm) | `benchmark_ascend.json` (`diferencia_max_cm`) |
| Equivalencia MindSpore ↔ numpy al entrenar | `metricas.json` (`equivalencia_numpy_max_cm`) |
| Precisión y detección por horizonte | `metricas.json` (`metricas`) |
| Motor y versión | `metricas.json` (`motor`) |

En la diapositiva de arquitectura, señalar **MindSpore, ModelArts, Ascend (CANN) y OBS** donde se usan: la regla de la
competencia lo exige.

## 4. Sin cupones todavía

El mismo entrenamiento corre en este PC con MindSpore para CPU, en un entorno aparte (Python 3.12):

```
%LOCALAPPDATA%\ViQu\venv-mindspore\Scripts\python -m central.modelo_borde --motor mindspore --datos datos\borde_export\borde_entrenamiento.parquet
%LOCALAPPDATA%\ViQu\venv-mindspore\Scripts\python -m herramientas.benchmark_borde --dispositivo CPU
```

### Resultado en este PC (2026-11-20; MindSpore 2.11.0 en CPU: i7-10750H, 24 GB)

| Medida | Valor |
|---|---|
| Entrenamiento (validación de 5 pliegues + modelo final) | 9 min 16 s |
| Precisión / detección del rojo, 15 min | 98,8 % / 95,1 % |
| Precisión / detección del rojo, 60 min | 96,7 % / 87,3 % |
| Precisión / detección del rojo, 120 min (tendencia) | 81,6 % / 71,3 % |
| Diferencia MindSpore ↔ numpy | 7 × 10⁻⁷ cm (son el mismo modelo) |
| Latencia por inferencia: MindSpore (grafo MindIR en CPU) / numpy | 0,53 ms / 0,02 ms en la primera medición; la que se entrega (`datos/modelos/borde/benchmark_cpu.json`, 1.000 repeticiones) da 0,27 ms / 0,011 ms |

Advertencias:
- **Métricas optimistas:** el umbral se elige sobre las mismas predicciones fuera de pliegue con que se mide (falta la
  validación anidada, pendiente en el registro interno del equipo).
- **Nivel simulado.**
- **La NPU no se justifica todavía:** en CPU, numpy es más rápido que MindSpore para un modelo tan chico (1.216
  parámetros), porque la llamada al grafo cuesta más que el cálculo. Recién conviene con el modelo temporal o la
  visión. La cifra que falta es la de **Ascend** (ModelArts u Orange Pi).
- **Selección del backend en el gateway:** si no hay MindSpore Lite pero sí MindSpore, usa el grafo MindIR en Ascend y,
  si no hay NPU, en CPU (`gateway/inferencia_borde.py`).
