# Un modelo para la quebrada y para la maqueta: perfiles de sitio, maqueta virtual y pantalla del gateway

Rama `ViQu-Huawei`, 2026-11-20. Resuelve las dos brechas P0 que encontró la revisión del código
(`Investigacion/08_Huawei/Analisis_Huawei_Innovation_ViQu.pdf`, versión 2):

1. el modelo de borde no funcionaba en la escala de la maqueta (pedía 60 min de historia y un rojo de ≈ 80 cm);
2. el pronóstico y su explicación no se veían en ninguna pantalla.

## 1. Perfiles de sitio («regiones») — `comun/perfiles.py`

El modelo de borde se entrena **una vez**, en las unidades de la quebrada piloto (perfil base). Cada sitio donde corre
tiene un perfil con tres escalas y, si conviene, una calibración propia:

| Perfil | Tiempo | Nivel | Lluvia | Rojo | Uso |
|---|---|---|---|---|---|
| `quebrada` (Santa Gracia, Coquimbo) | 1 | 1 | 1 | 80 cm | base: el modelo se entrena aquí; resultado idéntico al de antes |
| `maqueta` (poza D-201) | 15 min = 30 s | 80 cm = 12 cm | 0,1 | 12 cm | demostración física |
| otros (`perfiles/*.json`) | — | — | — | — | otra maqueta u otra región, con su propia calibración |

En el gateway (`gateway/inferencia_borde.py`):

```
variable del modelo = medida del sitio / escala          ventana del modelo = ventana del sitio / escala_tiempo
Δnivel del sitio    = a · Δmodelo · escala_nivel + b (+ Σ c_j x_j)     rojo ⇔ nivel + Δ ≥ umbral del sitio
```

El perfil activo es `VIQU_PERFIL` (`quebrada` por omisión; las maquetas empiezan con `maqueta`, p. ej.
`maqueta-sede`). La quebrada real no cambia: mismo modelo, mismas unidades, sin calibración.

## 2. Maqueta virtual — `simulacion/maqueta.py`

Física de la poza: estanque con orificio de fondo (Torricelli), `A·dh/dt = Q_entrada − Cd·a·√(2gh)`, rebalse a 25 cm,
bomba de 0–0,42 L/s, balde de 20 L (aluvión), 3 s de tránsito por el canal, radar con ruido de 0,15 cm. La bomba sigue
a la lluvia como un reservorio lineal (**hidrograma**): ese es el protocolo de operación de la maqueta (primero llueve,
después sube el caudal) y lo que la hace comparable con la quebrada.

Guion de la demostración (≈ 6 min):

| Tramo | Duración | Bomba | Lluvia | Qué se ve |
|---|---|---|---|---|
| normal | 120 s | 30 % | 0 | verde |
| llega la lluvia | 40 s | 35 % | 1,2 mm/min | verde; la IA empieza a mirar la lluvia |
| intermedio | 50 s | 70 % | 1,2 | **amarillo por reglas y «peligro previsto» de la IA** |
| creciente | 60 s | 100 % | 1,2 | el nivel cruza 12 cm: rojo por reglas |
| aluvión | 40 s | 100 % + balde | 1,0 | rojo; se corta el cable de ruptura |
| arrastre | 45 s | 100 % | 0,6 | N03 calla: ROJO por pérdida de señal |

```
VIQU_PERFIL=maqueta python -m simulacion.maqueta vivo              # tiempo real; la pantalla en #/gateway
VIQU_PERFIL=maqueta python -m simulacion.maqueta vivo --factor 4
python -m simulacion.maqueta guion                                  # niveles de equilibrio de cada tramo
```

Resultado con la lógica real del gateway (capa crítica + modelo de borde, 2026-11-20): **la IA prevé el rojo a los
195 s y las reglas lo marcan a los 255 s: 60 s de anticipación (≈ 30 min de la quebrada).**

## 3. Calibrar o reentrenar por maqueta — `herramientas/calibrar_perfil.py`

```
python -m herramientas.calibrar_perfil --perfil maqueta                       # 400 sesiones de la maqueta virtual
python -m herramientas.calibrar_perfil --perfil maqueta --bronze datos/bronze --mezclar   # + sesiones reales del kit
```

- Por horizonte se elige el modo (`escala`, `umbral`, `recta` o `residual`) con el mejor CSI fuera de pliegue
  (validación cruzada de 5 pliegues por sesión, 80 % de las sesiones); el 20 % restante queda solo para informar.
- La calibración **se adopta solo si** fuera de pliegue suma más (crecidas anticipadas − falsas alarmas) que el perfil
  sin calibrar. Si no, se guarda como evaluada y el perfil usa solo su escala.
- Queda en `datos/modelos/borde/calibraciones/<perfil>.json` (datos/ no va a git: se genera en cada equipo).

Resultado actual (sesiones simuladas):

| Horizonte (maqueta ≈ quebrada) | Sin calibrar: precisión / detección | Calibrado (residual) |
|---|---|---|
| 30 s ≈ 15 min | 67 % / 84 % | 82 % / 77 % |
| 60 s ≈ 30 min | 39 % / 57 % | 54 % / 59 % |
| 2 min ≈ 60 min | 13 % / 21 % | 18 % / 28 % |
| 4 min ≈ 120 min | 0 % / 0 % | 7 % / 46 % |

Por crecida (80 sesiones de prueba): sin calibrar anticipa 18 de 19 (mediana 45 s) con falsas alarmas en 16 de 61
sesiones sin rojo; calibrado, 19 de 19 (40 s) con 21 falsas alarmas. Fuera de pliegue, 24 contra 10: **la calibración
no se adopta**. El hallazgo para la tesis: **el modelo de la quebrada, solo con el cambio de escala, anticipa la crecida
de la maqueta**; la calibración mejora la precisión por instante, pero suma falsas alarmas. Con la maqueta física hay
que repetirlo con sus sesiones (`--bronze`).

Límites: sesiones simuladas; la física de la poza es la de diseño (se ajusta con la bomba real); a 2–4 min (≈ 60–120 min
de la quebrada) la maqueta no es predecible, igual que la quebrada a 120 min.

## 4. Pantalla del gateway — `gateway/estado_borde.py`, `GET /api/v1/borde`, `#/gateway`

- El gateway (real, simulación en vivo o maqueta virtual) publica cada 1–5 s una instantánea: semáforo por sensor,
  sin señal, nivel, subida, lluvia, motivos, **pronóstico por horizonte en unidades del sitio** y **explicación**
  (gradientes integrados; si hay ajuste del perfil aparece como un grupo más y la suma sigue cerrando).
- Mismo equipo: `datos/estado_borde.json`. Central en otro equipo: el reenviador la envía por mTLS a
  `POST /central/borde` (solo la última; nunca frena las tramas).
- `GET /api/v1/borde` y `GET /api/v1/borde/perfiles`. Sin sesión desde el mismo equipo (la pantalla de 7" del kit);
  desde otro equipo el middleware pide sesión.
- App: `#/gateway` a pantalla completa (sin barra; para la Orange Pi), el panel compacto bajo la franja de decisión del
  COGRID y, en Científico, la tarjeta del modelo con los perfiles, su calibración y la validación.

## 5. Mejoras del modelo base — `central/modelo_borde.py`

- **Umbral sin fuga:** cada pliegue se mide con el umbral elegido en los otros pliegues (antes, con las mismas
  predicciones con que se medía). Se guarda también la cifra optimista para comparar.
- **IC 95 %** por remuestreo de bloques de eventos y **métricas por crecida** (anticipadas, minutos de anticipación,
  falsas alarmas sostenidas por bloque).

Reentrenado con MindSpore 2.11 (CPU) el 2026-11-20:

| Horizonte | Precisión / detección sin fuga | Optimista (antes) |
|---|---|---|
| 15 min | 98,0 % / 93,7 % | 98,8 % / 95,1 % |
| 30 min | 97,6 % / 91,8 % | 97,7 % / 94,4 % |
| 60 min | 96,7 % / 86,6 % | 96,7 % / 87,3 % |
| 120 min | 78,2 % / 68,3 % | 81,6 % / 71,3 % |

Por crecida: 4 de las 6 series anticipadas (mediana 22,5 min) y ninguna falsa alarma en 112 series sin rojo. **Los IC
95 % son muy anchos (p. ej. detección a 15 min entre 0 % y 99 %): la base tiene solo 3 crecidas simuladas, vistas por 2
sensores (6 series), en 59 bloques.** Es la cifra que
hay que informar junto a las precisiones. Latencia en CPU: MindSpore 0,27 ms, numpy 0,011 ms (falta la de Ascend).

## 6. Pruebas

`pruebas/test_perfiles_maqueta.py` (11): escalas, igualdad con el modelo en la quebrada, conversión de la maqueta,
completitud de la explicación, calibración residual y no adoptada, física de Torricelli, guion, hidrograma, pantalla
del gateway, API y la herramienta de calibración. Total de la rama: 263 pasan, 1 omitida.
