# ViQu-Huawei: IA en el borde con Ascend y Huawei Cloud

Rama `ViQu-Huawei`. Adapta ViQu a la línea Innovation de Huawei ICT Competition 2026-2027 (inscripción hasta el
31-12-2026) **sin cambiar su enfoque**:
- la capa crítica determinista sigue decidiendo el semáforo;
- el encuadre sigue siendo de apoyo a la decisión (Ley 21.364);
- la red LoRa/Reticulum no cambia.

Lo que Huawei aporta es el **pronóstico en el borde**: el gateway pronostica aunque la central quede sin enlace.

Análisis de la competencia y de los ganadores de 2019 a 2026: `Investigacion/08_Huawei/`.

Diseño del sistema (contexto, dirección del dato, 23 procesos BPMN, roles y decisiones a cerrar): `diseno/`.

Despliegue en Huawei Cloud con presupuesto cero (ECS, RDS, DCS Redis, IoTDA, OBS, ModelArts, CodeArts):
`docs/HUAWEI_CLOUD.md`. Variables de sitio para otros climas: `docs/MANUAL_SITIOS.md`.

## 1. Arquitectura

```
nodos LoRa ─RNS─► gateway (Orange Pi AIpro · Ascend 310B)            ─mTLS 1.3─► central (PostgreSQL o GaussDB)
                   ├─ capa crítica: Kalman + reglas + pérdida de señal     │
                   ├─ pronóstico de borde: MindSpore Lite en Ascend        └─ XGBoost + SHAP (referencia)
                   │   (CPU o numpy si no hay NPU)
                   └─ copia opcional ─MQTT/TLS─► Huawei Cloud IoTDA (LA-Santiago)
```

| Pieza | Archivo | Tecnología Huawei | Sin Huawei |
|---|---|---|---|
| Entrenamiento del modelo de borde | `central/modelo_borde.py` | **MindSpore** (Orange Pi AIpro, ModelArts o Python 3.9–3.11) → `borde.mindir` | scikit-learn → `borde.npz` |
| Inferencia en el gateway | `gateway/inferencia_borde.py` | **MindSpore Lite** sobre **Ascend** (CANN) | numpy, mismo resultado |
| Copia en la nube y configuración a distancia | `gateway/huawei_iotda.py` | **IoTDA** (MQTT, X.509 o secreto; sombra con las variables del sitio) | no se usa |
| Caché compartida de la central | `comun/cache.py` | **DCS for Redis** | archivos en `datos/` |
| Base de la central | `config.DB_URL` | **GaussDB / RDS for PostgreSQL** (compatible) | PostgreSQL local |
| Archivo Bronze | `datos/bronze/*.parquet` | **OBS** (sincronizar la carpeta) | disco local |

El modelo de borde es un perceptrón multicapa (32-16 neuronas) con una salida por horizonte. Usa las variables que el
gateway calcula con las tramas (`FEATURES_BORDE`): sin humedad ni hora del día. Se valida igual que el modelo principal
(GroupKFold por eventos, umbral F-beta de `config.MODELO_UMBRAL`, hoy F1) y queda **como comparación**: XGBoost + SHAP sigue siendo el de
referencia.

### Novedades (2026-11-20): un modelo para la quebrada y la maqueta

Detalle en `docs/PERFILES_Y_MAQUETA.md`:
- **perfiles de sitio** (`comun/perfiles.py`): el mismo modelo corre en la quebrada y en la maqueta (15 min = 30 s,
  80 cm = 12 cm), con calibración propia por maqueta o región;
- **maqueta virtual** con la física de la poza y el guion de la demo; la IA anticipa el rojo 60 s (≈ 30 min);
- **pantalla del gateway** en la app (`#/gateway`, panel del COGRID): semáforo, pronóstico y explicación del borde;
- **métricas sin fuga**, IC 95 % y métricas por crecida en el modelo de borde.

### Novedades (2026-11-19, segunda parte)

- **Explicación en el borde:** cada pronóstico del gateway trae `explicacion`: gradientes integrados (32 pasos) del
  mismo perceptrón, agrupados como los «jugadores» de SHAP. Por ejemplo: «lluvia de 15 min–1 h +12 cm (55 %)». Cumple
  la completitud (la suma da la predicción menos la de referencia) y toma ≈ 0,2 ms en CPU (`comun/mlp_numpy.py`).
- **Muestreo por bloques** de eventos completos al entrenar el modelo de borde: métricas comparables con las del modelo
  principal.
- **Estado del modelo de borde en la API:** `GET /api/v1/monitoreo/borde` (Científico y Tesista) da el motor, las
  métricas, los formatos y la latencia. La vista Científico lo muestra en la tarjeta «Pronóstico en el borde».
- **Semáforo LED local** (`gateway/semaforo_local.py`, `VIQU_SEMAFORO`) y **perfil maqueta** (`VIQU_PERFIL=maqueta`):
  ver `docs/PROTOTIPO_Y_MAQUETA.md`.
- **Para el jurado:**
  - modo «Pitch 5 min» en la feria (normal → intermedio → catastrófico, con el guion en pantalla);
  - selector español/inglés en el menú «⋯»;
  - `README_EN.md`.

## 2. Hardware

| Equipo | Para qué | Nota |
|---|---|---|
| **Orange Pi AIpro (Ascend 310B)** | gateway con NPU | La misma base del Gran Premio 2026 (*ParaVision*). Consumo de pocos W, compatible con el perfil del gateway (5–12 W). Cotizar en Chile |
| Atlas 200I DK A2 | alternativa de Huawei | más caro; mismo software (CANN + MindSpore Lite) |
| T-Beam Supreme con firmware RNode | radio LoRa del gateway | sin cambios (USB) |
| AR502H (opcional) | gateway industrial con 4G | no trae LoRa ni NPU: solo enlace troncal |

## 3. Instalación en el gateway (Orange Pi AIpro, Ubuntu de Huawei)

1. Instalar CANN y MindSpore Lite para Ascend, según la guía de la placa. Las versiones dependen de la imagen del
   sistema: anotar las que se usen.
2. `pip install -r requirements-huawei.txt` (paho-mqtt; MindSpore solo si se entrena en la placa).
3. Copiar `datos/modelos/borde/` (`borde.npz` y, si existe, `borde.mindir`) desde la central.
4. Arrancar el gateway como siempre (`python -m gateway.rns_gateway --puerto /dev/ttyACM0`). Al iniciar, carga el
   pronosticador con el mejor backend disponible: `ascend` → `cpu-mslite` → `numpy`. Para forzar uno, usar la variable
   `VIQU_BACKEND_BORDE`.
5. IoTDA (opcional): crear el producto y el dispositivo en la consola de IoTDA, con el servicio `ViQuEstado` y las
   propiedades `estado`, `nivel_kf`, `subida_15min`, `lluvia_1h`, `vib_nivel`, `confirmado`, `prob_flujo_regional`,
   `sin_senal`, `pronostico_rojo` y `pronostico_horizonte_min`. Luego definir `VIQU_IOTDA_HOST`, `VIQU_IOTDA_DEVICE` y
   `VIQU_IOTDA_SECRET`. **El secreto va solo en el entorno, nunca en el repositorio.**

## 4. Entrenar

```
python -m central.modelo_borde                     # MindSpore si está instalado; si no, scikit-learn
python -m central.modelo_borde --motor mindspore   # exige MindSpore (exporta también borde.mindir)
```

Las métricas quedan en `datos/modelos/borde/metricas.json`. Con nivel simulado (TRL 3) miden cuánto aprende del
simulador, igual que el modelo principal (DATOS_MODELO.md §1).

**Validación anidada (las cifras de la competencia).** Las de `metricas.json` eligen el umbral con predicciones de
los otros pliegues, que vienen de modelos que sí entrenaron con el pliegue medido (fuga pequeña). La anidada elige
el umbral solo con pliegues internos del entrenamiento y no toca el modelo guardado:

```
python -m central.modelo_borde --anidada --datos datos/borde_export/borde_entrenamiento.parquet
python -m central.modelo_borde --anidada --motor mindspore --datos ...   # en ModelArts (misma red, MindSpore)
```

Resultado en `datos/modelos/borde/metricas_anidada.json` (2026-12-05, scikit-learn, 149.567 filas, 59 bloques,
3 crecidas simuladas vistas por 2 sensores, es decir, 6 series; precisión / detección del ROJO): 15 min 93,6 % /
98,1 %; 30 min 96,6 % / 94,4 %; 60 min 84,5 % / 97,4 %; 120 min 69,2 % / 84,0 %. Por crecida: 4 de las 6 series
avisadas antes del rojo (mediana 62,5 min), ninguna falsa alarma en 112 series sin rojo. Con solo 3 crecidas los IC
95 % por bloques son muy anchos (detección a 15 min: 17–100 %): informar siempre el número de crecidas junto a la cifra. Las cifras anteriores de la presentación (98,8 % / 95,1 % a 15 min) eran las
optimistas (un umbral elegido con todos los datos).

## 5. Qué mostrar en la competencia

| Criterio del jurado | Evidencia |
|---|---|
| Funcionalidad | maqueta física con un nodo real + gateway Orange Pi + semáforo; la vista COGRID con la franja de decisión |
| Complejidad técnica | latencia de inferencia en Ascend frente a numpy (campo `ms` de `res["pronostico"]`); misma salida en ambos backends |
| Beneficio social | el aluvión del 18-07-2026 en Santa Gracia; alerta aunque se corte la red celular; pérdida de señal como evidencia |
| Creatividad | ningún ganador entre 2019 y 2026 trató aluviones ni alerta temprana hidrometeorológica |

## 6. Límites

- `borde.mindir` y la ruta Ascend **no se han probado en una placa**: el código sigue la API de MindSpore Lite 2.x y
  vuelve a numpy si falla. Probarlo apenas llegue la Orange Pi AIpro.
- MindSpore no se instala en el Python 3.15 del PC de desarrollo: se entrena en la placa, en ModelArts o en un entorno
  aparte. scikit-learn genera el mismo formato `.npz` para no bloquear el desarrollo.
- La competencia exige código abierto en las etapas regional y global: revisar la licencia del repositorio y que no haya
  claves (`credenciales.json` ya está en `.gitignore`). El repositorio de la competencia trae la licencia propuesta (Apache-2.0 para el
  código, CC BY 4.0 para documentos) y sigue **privado**: no llamarlo «código abierto» hasta publicarlo.
- **Huawei Cloud no está desplegado.** El despliegue de un comando (`huawei_cloud/desplegar_ecs.sh`) se probó en un
  servidor Ubuntu limpio, no en un ECS. La imagen Docker no se ha construido y el cliente de IoTDA solo se probó con
  mensajes simulados (falta verificar el `client_id` para X.509). OBS es una sincronización de carpeta, sin código, y
  CodeArts no tiene pipeline en el repositorio. Hablar de la nube en futuro hasta desplegarla (diciembre de 2026).
- **Un solo sitio configurado.** Solo Santa Gracia (lluvia) tiene archivo de sitio. Deshielo, lago glaciar y volcánico
  están en `comun/sitio.py` y en las pruebas, sin sitio real. El modelo de borde aprendió de la lluvia de Coquimbo:
  otro clima necesita sus propios datos y reentrenar; lo que se adapta solo con configuración son las reglas de alerta.
