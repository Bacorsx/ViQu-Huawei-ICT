# Manual: configurar ViQu para un sitio nuevo (otro clima, otra quebrada)

ViQu usa **el mismo programa y el mismo modelo** en cualquier ambiente. Lo que cambia de un lugar a otro son
**variables de sitio**, guardadas en un archivo `sitios/<id>.json`. Este manual explica cada variable, de dónde sale
su valor y cómo activarla. No hace falta programar ni reentrenar el modelo.

> Hoy hay un solo sitio real, **Santa Gracia** (`sitios/santa-gracia.json`), con los mismos valores que el proyecto
> usaba antes. `sitios/plantilla-sin-umbral-regional.json` es una plantilla para copiar: no es un lugar real.

## 1. Qué decide cada variable

| Variable | Qué controla | Valor en Santa Gracia | De dónde sale en un sitio nuevo |
|---|---|---|---|
| `tipo_fenomeno` | Qué evidencia confirma un ROJO (ver §2) | `pluvial` | El origen de las crecidas del lugar (SERNAGEOMIN, DGA, historia local) |
| `umbral_regional` | Regla «lluvia del día y del anterior» del semáforo | `coquimbo-mardones-2019` | Un estudio publicado para la región; si no hay, `null` (la regla se apaga) |
| `isoterma.conservadora_m` | Isoterma 0 °C que se usa sin pronóstico | 3000 | Isoterma alta de los temporales de la zona (lado seguro) |
| `isoterma.max_valida_m` | Tope de calibración del umbral regional | 3500 | El rango del estudio del umbral |
| `isoterma.banda_sin_pronostico_m` | Rango con que se informa la probabilidad | [2000, 3500] | Isotermas mínima y máxima de los temporales |
| `isoterma.lluvia_min_mm` | Lluvia mínima (día + anterior) para evaluar el umbral | 10 | El rango del estudio |
| `celeridad_m_s` | Velocidad supuesta del frente (llegada aguas abajo y simulador) | 5,0 | Supuesto hasta medirla (§4) |
| `alerta.amarillo` / `alerta.rojo` | Nivel, subida en 15 min y lluvia en 1 h | 40/10/5 y 80/25/12 | Supuesto hasta levantar la sección (§4) |

Lo **medido en terreno** manda sobre el archivo del sitio:
- `datos/sitio/umbrales.json` (de `herramientas/umbrales_sitio.py`) reemplaza `alerta`;
- `datos/sitio/onda.json` (de `herramientas/desfase.py`) reemplaza `celeridad_m_s`.

## 2. Tipos de fenómeno

Un ROJO que solo se apoya en el nivel del propio sensor queda **«sin confirmar»** hasta que aparece otra evidencia.
La vibración del suelo y el cable de ruptura siempre cuentan. El resto depende del tipo:

| Tipo | Dónde en Chile | Evidencia que confirma | Por qué |
|---|---|---|---|
| `pluvial` | Norte Chico, zona central, desierto | lluvia, vecino | Sin lluvia, un rojo es más probablemente un sensor dañado |
| `nival` | Cordillera de los Andes | lluvia, vecino, subida | El deshielo sube el nivel con poca lluvia |
| `glaciar` | Patagonia (lagos glaciares) | vecino, subida | El vaciamiento de un lago llega sin lluvia |
| `volcanico` | Sur volcánico | vecino, subida | Lahares por erupción o por lluvia sobre ceniza |

«Subida» significa que el nivel subió al ritmo del rojo (`alerta.rojo.subida_15min_cm`), no un valor fijo y raro.
Las listas están en `comun/sitio.py` (`TIPOS_FENOMENO`).

## 3. Paso a paso para un sitio nuevo

1. **Copiar la plantilla:** `sitios/plantilla-sin-umbral-regional.json` → `sitios/<id>.json`, con un `id` de letras,
   números y guiones (el mismo que el nombre del archivo).
2. **Elegir el tipo de fenómeno** con la tabla del §2.
3. **Umbral regional:** si la región tiene una ecuación publicada, agregarla a `UMBRALES_REGIONALES` en
   `comun/sitio.py` con su fuente y poner su id. Si no hay estudio, dejar `null`. **No inventar coeficientes.**
4. **Isoterma:** poner la isoterma alta de los temporales de la zona en `conservadora_m`.
5. **Celeridad y umbrales:** dejar los de referencia hasta medir (§4).
6. **Revisar el archivo:**
   ```
   python -m comun.sitio --validar sitios/<id>.json
   ```
7. **Activarlo** en el gateway y en la central con la variable de entorno `VIQU_SITIO=<id>` y reiniciar. Revisar lo
   aplicado con `python -m comun.sitio`.
8. **Primera temporada en modo observación:** el semáforo funciona con las reglas. El pronóstico del modelo se mira,
   pero no se usa para decidir, hasta calibrar el perfil (`herramientas/calibrar_perfil.py`) con datos del sitio.

## 4. Reemplazar los supuestos por mediciones

| Supuesto | Cómo se mide | Comando |
|---|---|---|
| Umbrales de nivel | Levantamiento de la sección del cauce y cota del punto de daño | `python -m herramientas.umbrales_sitio --nodo N --seccion ... --cota-dano ... --escribir` |
| Celeridad | Desfase de la crecida entre dos sensores de la misma quebrada | `python -m herramientas.desfase --arriba 1 --abajo 3 --escribir` |
| Isoterma | Llega sola: la central la baja del pronóstico (o por la sombra de IoTDA) | — |

## 5. Cambiar la configuración a distancia (Huawei Cloud IoTDA)

Con IoTDA configurado (`docs/HUAWEI_CLOUD.md`), las variables del sitio se pueden enviar al gateway desde la nube como
**propiedades deseadas** (sombra del dispositivo). El gateway acepta solo los campos de este manual, los valida igual
que `--validar` y los aplica al vuelo. Lo que no pase la validación se rechaza y queda en el registro del gateway.

## 6. Qué NO cambia con el archivo del sitio (límites)

- **El modelo de pronóstico no se reentrena.** Recibe las mismas variables. Su ajuste a un sitio nuevo es la
  calibración del perfil (paso 8), con datos del sitio.
- La variable `prob_flujo_regional` del modelo se entrenó con la ecuación de Coquimbo. En un sitio sin umbral
  regional, el semáforo no usa esa regla. El modelo sí la sigue calculando para su entrada, hasta reentrenarlo con
  variables normalizadas por sitio (mejora pendiente).
- Los coeficientes de un umbral regional son de un estudio: un sitio de otra región no debe heredar los de Coquimbo.

## 7. Lista de revisión antes de operar

- [ ] `python -m comun.sitio --validar sitios/<id>.json` dice «correcto».
- [ ] El tipo de fenómeno está justificado con una fuente (en `fuente` del archivo).
- [ ] El umbral regional tiene estudio publicado, o es `null`.
- [ ] La sección del cauce está medida, o los umbrales están marcados como «referencia».
- [ ] COGRID / SENAPRED del lugar sabe que la primera temporada es de observación.
