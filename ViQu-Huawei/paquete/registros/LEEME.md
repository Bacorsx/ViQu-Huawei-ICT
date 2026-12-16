# Registros de entrenamiento e inferencia del modelo de borde

Salida tal cual de las corridas del 2026-12-09, sobre la tabla del paquete
(`paquete/datos/borde_export/borde_entrenamiento.parquet`: 149.567 filas, 59 bloques). Cada archivo empieza con el
comando, la fecha y la versión de Python.

| Archivo | Qué es |
|---|---|
| `validacion_anidada.log` | Validación anidada por eventos (scikit-learn, misma red): de aquí salen las cifras del formulario y de la presentación. Se escribió en una carpeta aparte, sin tocar el modelo publicado |
| `entrenamiento_mindspore.log` | Entrenamiento con MindSpore 2.11 en CPU (Python 3.12): validación por bloques, modelo final y exportación a MindIR. Se escribió en una carpeta aparte; el modelo publicado (`paquete/datos/modelos/borde/`) es el del 2026-11-20 |
| `inferencia_mindspore_cpu.log` | Inferencia del `borde.mindir` publicado con MindSpore en CPU: 1000 repeticiones, latencia y diferencia máxima con numpy |
| `comparacion_reglas.log` | 2026-12-15: la MISMA validación anidada (cifras idénticas a `validacion_anidada.log`) y, por crecida, cuándo avisan las reglas solas, el pronóstico y ambos; explica las dos series sin aviso previo. Resultado en `paquete/datos/modelos/borde/comparacion_reglas.json` |
| `inferencia_demo_numpy.log` | Pronóstico del gateway 60 min antes de que cada crecida cruce el rojo, con el modelo publicado (backend numpy, los mismos pesos que el MindIR) |

Para repetirlas (desde `ViQu-Huawei/`):

    python -m central.modelo_borde --anidada --datos paquete/datos/borde_export/borde_entrenamiento.parquet
    python -m herramientas.comparar_reglas --datos paquete/datos/borde_export/borde_entrenamiento.parquet
    python -m central.modelo_borde --motor mindspore --datos paquete/datos/borde_export/borde_entrenamiento.parquet
    python -m herramientas.benchmark_borde --dispositivo CPU --dir <copia de paquete/datos/modelos/borde>
    python -m herramientas.demo_borde --backend numpy

Ojo: las dos primeras escriben en `datos/modelos/borde/`; para no reemplazar el modelo, antes defina `EDGE_MODELOS`
con otra carpeta.

## Cómo leer las cifras

- Las cifras del formulario y de la presentación son las de `validacion_anidada.log` (umbral elegido en un pliegue
  interno, sin ver los datos que se miden). Repetida hoy, da lo mismo que `metricas_anidada.json` del paquete.
- `entrenamiento_mindspore.log` muestra la validación simple por bloques (umbral elegido con los otros pliegues), que
  es otra medida; por eso sus cifras no son las del formulario. Dos corridas seguidas dieron el mismo resultado.
- La latencia depende de la carga del equipo: 0,27 ms por inferencia con MindSpore en CPU el 2026-11-20
  (`benchmark_cpu.json`), 0,49 ms en esta corrida. Siempre bajo 1 ms; en Ascend falta medirla en la placa.

## Reglas solas frente a reglas + pronóstico (`comparacion_reglas.log`)

En las 6 series con rojo (3 crecidas simuladas × 2 sensores) y 112 sin rojo:

| Método | Aviso antes del cruce del rojo | Mediana | Falsas alarmas |
|---|---|---|---|
| Reglas solas, rojo | 1 de 6 | 5 min | 0 de 112 |
| Reglas solas, amarillo o más | 6 de 6 | 92,5 min | 10 de 112 |
| Pronóstico (15–60 min) | 4 de 6 | 62,5 min | 0 de 112 |
| Reglas (rojo) + pronóstico | 5 de 6 | 60 min | 0 de 112 |

Las dos series que el pronóstico no anticipó: bloque 5, sensor 1 (subida de 38 cm en 15 min, más rápida que el
pronóstico; el rojo de las reglas por subida avisó 5 min antes) y bloque 5, sensor 3 (el pronóstico llegó a 72 cm,
bajo su umbral de alarma). El panel Científico muestra estas cifras; las del modelo publicado (validación simple por
bloques: 98 % / 94 % a 15 min, mediana 22,5 min) aparecen aparte, rotuladas como otra medida.
