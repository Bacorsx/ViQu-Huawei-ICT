# Guía de estilo de la app (claro y oscuro, lectura fácil)

Esta guía explica cómo aplicar a la app actual (Streamlit, `visualizacion/`) el formato del visor anterior, descrito
en [`DISENO_UX_UI.md`](DISENO_UX_UI.md). Persigue tres objetivos:

- que la app se vea bien en **claro y en oscuro**;
- que el **revisor** encuentre la evidencia sin ayuda;
- que **cualquiera entienda** el estado de un vistazo.

La prueba `pruebas/test_ui_tema.py` vigila las reglas de las secciones 1, 2 y 7.

## 1. Colores: siempre por token

Hay **una sola fuente** de colores: `visualizacion/ui.py → TOKENS`, con los modos `claro` y `oscuro`.
`.streamlit/config.toml` repite los mismos valores en `[theme.light]` y `[theme.dark]`; una prueba comprueba que
coincidan. **Ninguna página escribe un color** (`#…`, `white`, `black`): la prueba falla si lo hace.

| Dónde | Cómo |
|---|---|
| HTML, CSS o SVG propio (`st.html`, `st.markdown(unsafe_allow_html=True)`) | `var(--nombre)`. En SVG, como `style="fill:var(--texto)"`, porque el atributo `fill="var(…)"` no funciona |
| Python (Altair, pydeck, gráficos) | `ui.T("nombre")` devuelve el color del tema activo. `ui.T("serie")` devuelve la paleta de categorías |
| Estados y roles | `ui.color_estado("ROJO")`, `ui.color_rol("relay")`, o los nombres de token `ui.TOKEN_ESTADO` / `ui.TOKEN_ROL` |
| Componentes de `ui` | Reciben el **nombre** del token: `ui.kpi("Batería", "3,2 V", "carga 82 %", "verde")` |
| pydeck | `ui.rgb(ui.T("acento"), 200)` → `[r, g, b, a]` |

### Tokens

Valor claro / valor oscuro:

| Token | Claro | Oscuro | Para |
|---|---|---|---|
| `fondo`, `panel`, `panel2`, `borde` | `#f4f6f8`, `#ffffff`, `#f0f3f6`, `#dde3e9` | `#0d151a`, `#121d23`, `#18262e`, `#24353f` | Superficies |
| `texto`, `suave`, `tenue` | `#17232c`, `#566672`, `#5f6e79` | `#dce6ea`, `#a7b8c1`, `#7f949f` | Texto principal, secundario y notas |
| `acento`, `acento_suave`, `sobre_acento` | `#0b6bcb`, `#e3effb`, `#ffffff` | `#4fb3f7`, `#15344a`, `#06121a` | Enlaces, selección, botón primario |
| `verde`, `amarillo`, `rojo`, `violeta`, `gris` | `#177a45`, `#8f6400`, `#c8322a`, `#6b4bc4`, `#616f79` | `#3fb67a`, `#f2b33d`, `#f0645c`, `#b3a6ff`, `#7f949f` | ✓ Normal, ⚠ Atención, ⛔ Peligro, ⛔ sin confirmar, … sin dato |
| `sobre_estado` | `#ffffff` | `#0d151a` | Texto sobre un color de estado |
| `rep`, `gw`, `central` | `#6b5bd6`, `#0d7799`, `#17232c` | `#a99cf5`, `#4fc3e8`, `#dce6ea` | Repetidor, gateway y central |
| `ocre`, `tierra`, `lluvia`, `humedad` | `#b0793b`, `#8a4b2a`, `#2f80d1`, `#177a45` | `#d9a35f`, `#d9926a`, `#4fa3f7`, `#3fb67a` | Terreno, etapas del medallón, series de lluvia y humedad |

### Contraste exigido

La prueba calcula la luminancia relativa de cada par:

- **texto** (`texto`, `suave`, `tenue`, `acento` y estados) sobre `fondo`, `panel` y `panel2`: al menos **4,5:1**
  (WCAG 1.4.3);
- **gráficos** (`rep`, `gw`, `ocre`, `lluvia`, `serie`…) sobre las mismas superficies: al menos **3:1** (WCAG
  1.4.11);
- `sobre_estado` sobre cada color de estado y `sobre_acento` sobre `acento`: al menos **4,5:1**;
- texto blanco sobre el **color de cada capa**: al menos **4,5:1**. Por eso la capa 2 usa `#946226` (5,2:1) en vez
  del `#b0793b` del visor (3,7:1).

## 2. Claro y oscuro

- La app **sigue al sistema**. Se cambia en **⋮ → Settings → Theme**.
- Las piezas propias cambian solas. `ui.estilos()` publica los tokens claros en `:root` y los oscuros en dos
  reglas: `@media (prefers-color-scheme: dark)` y `:root[data-tema=oscuro]`. Además instala un detector
  (`_DETECTOR`) que cada segundo lee el color de fondo que Streamlit pinta y marca `<html data-tema="claro|oscuro">`.
  Así también sigue el cambio hecho en Settings, sin recargar.
- Los gráficos de Altair y los mapas de pydeck toman el color en Python con `ui.T()`, que lee `st.context.theme`.
  Si se cambia el tema con la página abierta, los gráficos se actualizan en la siguiente vuelta: en vivo, cada 4 s.
- **En oscuro no se invierte la paleta:** se aclaran los colores de estado y el texto sobre ellos pasa a oscuro.
- El texto sobre la franja, la pastilla de capa y los números de los pasos es siempre blanco, sobre el color de la
  capa.

## 3. Estructura de cada página

1. Llamar `ui.cabecera("clave")` primero. Pone:
   - la franja con el color de la capa, el logo, «Capa N», el título y el público;
   - el estado «En vivo» y la hora del escenario, que se actualizan solos;
   - debajo, el aviso legal (Ley 21.364) y el botón **«Guía de esta vista»**.
2. **Primero el estado:** el semáforo, el chip o los KPI que responden la pregunta de la capa.
3. **Después el detalle:** gráficos y tablas, con lo técnico en `st.expander`.
4. Una idea por bloque, con un título corto (`st.markdown("#### …")`) que diga qué se mira.

Cada capa responde una pregunta:

| Capa | Pregunta | Lo primero que se ve |
|---|---|---|
| 4 · Autoridad | ¿Hay que actuar? | Semáforo gigante y pasos numerados |
| 3 · Operación | ¿Dónde, cuánto y qué se espera? | Mapa con estados, tarjeta por sensor, nivel con umbrales |
| 2 · Datos y modelo | ¿El dato es confiable y el modelo cumple? | Camino del dato con cifras, validación ✓/✗ |
| 1 · Red y equipos | ¿Cómo funciona el terreno? | Cada equipo por dentro y la topología |
| Costos | ¿Cuánto cuesta? | Inversión, operación y total a 1, 5 y 10 años |

## 4. Componentes (`visualizacion/ui.py`)

| Función | Uso | Ejemplo |
|---|---|---|
| `cabecera(clave)` | Inicio de cada capa | `ui.cabecera("operacion")` |
| `semaforo(estado, titulo, detalle)` | La respuesta grande | `ui.semaforo("ROJO", "Quebrada Santa Gracia", "nivel de crecida")` |
| `chip(estado)` / `chip_html(estado)` | Estado de un equipo (`st.badge` o HTML) | `ui.chip("AMARILLO")` → ⚠ Atención |
| `kpi(etiqueta, valor, nota, token)` | Una cifra con borde de color | `ui.kpi("Último dato", "21:20", "hora del escenario", "acento")` |
| `pasos(lista, color)` | Qué hacer, numerado | `ui.pasos(["Avisar al COGRID", "…"], ui.CAPAS["autoridad"][3])` |
| `sin_datos(que, como)` | Estado vacío con instrucción | `ui.sin_datos("Sin predicción", "el sensor necesita 1 h de datos")` |
| `grafico_serie(df, {col: token}, umbrales=…)` | Serie de tiempo con umbrales punteados y rotulados | Ver abajo |
| `ventana(clave)` | Tarjeta de la capa en la portada | — |
| `guia(clave)` y `GUIAS` | Texto de «Guía de esta vista» | — |

```python
ui.grafico_serie(niv, {"nivel (cm)": "acento", "lectura cruda (cm)": "tenue"},
                 umbrales={"⚠ Atención": (40, "amarillo"), "⛔ Peligro": (80, "rojo")},
                 alto=300, eje_y="cm", secundarias={"lectura cruda (cm)"})
```

**Estados:** usar siempre `ui.ESTADO` (icono, texto, color de badge y explicación) y `ui.estado_de()` para
normalizar. Nunca solo un punto de color.

## 5. Redacción

- Español claro y unidades siempre: «4 cm», «1,5 mm/h», «3.194 mV», «hace 2 min».
- El término técnico se explica la primera vez: «filtro de Kalman (suaviza la lectura del radar)», «SHAP (cuánto
  aportó cada variable)».
- Los títulos dicen qué se ve («Nivel de N01 y umbrales»), no el nombre interno («gold_serie_5min»).
- Los estados vacíos dicen qué hacer: «Sin predicción: el sensor necesita al menos una hora de datos».
- Las cifras van en formato chileno (`ui.miles`, `ui.clp`, `ui.millones`) y las horas en America/Santiago
  (`ui.hora`).

## 6. Para el revisor

- **Portada → «Recorrido sugerido para la revisión (5 min)»:** propone el orden 4 → 3 → 2 → 1 → Costos (de lo
  general a lo técnico), con una línea por vista sobre qué demuestra.
- **Cada capa → «Guía de esta vista»** (arriba a la derecha): 2 a 5 puntos que dicen qué mirar y qué demuestra
  frente al informe. Están en `ui.GUIAS` y la prueba exige que existan para todas las capas.
- **La evidencia está en lugares fijos:**

  | Evidencia | Dónde |
  |---|---|
  | Validación frente al informe (✓/✗ por criterio) | Capa 2 → «Validación del modelo» |
  | Calidad del modelo frente a la persistencia | Capa 3 → «Calidad del modelo» |
  | Lluvia real y eventos documentados con su fuente | Capa 2 → «Análisis histórico» |
  | Encuadre legal | Aviso en todas las capas |

- **Imprimir** (Ctrl+P) deja solo el contenido, sin la barra de Streamlit y con los colores de estado exactos.
  Sirve para anexar la capa 4 o la de costos al informe.

## 7. Lista de control para una página nueva o cambiada

- [ ] Empieza con `ui.cabecera(clave)`, y la capa tiene su entrada en `ui.CAPAS` y en `ui.GUIAS`.
- [ ] No hay colores escritos: solo `ui.T()`, `var(--…)` o nombres de token (lo revisa `test_ui_tema`).
- [ ] Cada estado lleva icono y texto (`ui.ESTADO`).
- [ ] Lo primero que se ve responde la pregunta de la capa; lo técnico está en desplegables.
- [ ] Cada gráfico tiene título con unidad, y sus umbrales punteados están rotulados.
- [ ] Los estados vacíos llevan instrucción (`ui.sin_datos`).
- [ ] Se revisó en **claro y en oscuro**: ⋮ → Settings, o capturas con Chrome sin interfaz emulando
      `prefers-color-scheme`.
- [ ] Las pruebas pasan: `python -m pytest pruebas`.
