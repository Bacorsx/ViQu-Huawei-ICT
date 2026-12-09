# Diseño UX/UI del visor anterior (Vigía Quebrada)

Este documento analiza la interfaz del prototipo anterior: qué decisiones de diseño tomó y cómo se veía. Sirve de
referencia para la app actual; la guía para aplicarlo está en [`GUIA_ESTILO.md`](GUIA_ESTILO.md).

**Dónde está el código:** el visor completo está en la rama `Simulacion-de-5-capas`, en
`edge_iot_prototipo/visor/`. La carpeta local `edge_iot_prototipo/` de esta rama solo guarda restos sin versionar.
Para leerlo:

```bash
git show origin/Simulacion-de-5-capas:edge_iot_prototipo/visor/comun/tokens.css
```

| Archivo | Qué contiene |
|---|---|
| `comun/tokens.css` | Colores claro y oscuro, escalas de espaciado, radios y tipografía, color por capa, accesibilidad |
| `estilo.css` | Componentes base: cabecera, mapa, KPI, estados, tablas, botones, gráficos |
| `comun/capas.css` | Estructura de cada ventana, lanzador, tablero de 12 columnas, semáforo, pestañas agrupadas, impresión |
| `comun/cabecera.js` | Cabecera común: identidad de la capa, conexión, reloj del escenario, sonido y botón de tema ◐ |
| `comun/graficos.js` | Gráficos SVG propios, sin librerías, con umbrales punteados y bandas |
| `comun/guia.js` | Recorrido guiado paso a paso en un diálogo |
| `index.html` y `*.html` | Lanzador y una página por capa |

Es HTML, CSS y JavaScript propios, sin frameworks; el mapa usa Leaflet. Todo funciona sin Internet.

## 1. Principios

1. **Una vista por público.** Hay cinco ventanas independientes y cada una sirve a un público: simulación (equipo
   técnico), tratamiento de la información (ingeniería de datos), visualización técnica (operadores), público
   general (comunidad) e inversionistas. Ninguna enlaza a las otras; el lanzador las abre.
2. **Identidad por color.** Cada capa tiene un color propio. Se ve en una franja de 4 px sobre la cabecera, en la
   pastilla «Capa N» y en el subrayado de las pestañas activas.
3. **El estado nunca depende solo del color.** Siempre lleva icono y texto (✓ Normal, ⚠ Atención, ⛔ Peligro), para
   que se lea con daltonismo y en blanco y negro.
4. **Primero el estado, después el detalle.** Arriba van la cifra o el semáforo; abajo, la tabla y el gráfico.
5. **Claro por defecto** (pensado para el proyector) y **oscuro** según el sistema o con el botón ◐, que guarda la
   elección.
6. **Accesible desde el diseño:** contraste mínimo de 4,5:1, objetivos táctiles de 44 px, foco visible, enlace
   «saltar al contenido» y respeto de `prefers-reduced-motion`.
7. **Lenguaje claro en español, con unidades.** Los términos técnicos se explican, y los estados vacíos dicen qué
   hacer.

## 2. Tokens de diseño (`comun/tokens.css`)

### Colores

| Token | Claro | Oscuro | Uso |
|---|---|---|---|
| `--fondo` | `#f4f6f8` | `#0d151a` | Fondo de la página |
| `--panel` | `#ffffff` | `#121d23` | Tarjetas, cabecera, paneles |
| `--panel2` | `#f0f3f6` | `#18262e` | Fondos secundarios: KPI, filas, controles |
| `--borde` | `#dde3e9` | `#24353f` | Bordes y divisiones |
| `--texto` | `#17232c` | `#dce6ea` | Texto principal |
| `--suave` / `--tenue` | `#566672` / `#5f6e79` | `#a7b8c1` / `#7f949f` | Texto secundario y notas |
| `--acento` | `#0b6bcb` | `#4fb3f7` | Enlaces, botón primario, foco |
| `--verde` / `--amarillo` / `--rojo` / `--gris` | `#177a45` / `#8f6400` / `#c8322a` / `#687680` | `#3fb67a` / `#f2b33d` / `#f0645c` / `#7f949f` | Estados del semáforo |
| `--sobre-estado` | `#ffffff` | `#0d151a` | Texto sobre un color de estado: blanco en claro, oscuro en oscuro |
| `--rep` / `--gw` / `--central` | `#6b5bd6` / `#0b6bcb` / `#17232c` | `#a99cf5` / `#4fb3f7` / `#dce6ea` | Repetidor, gateway y central en el mapa |

**La regla del oscuro:** no es invertir la paleta. Los colores de estado se aclaran (verde `#3fb67a`, amarillo
`#f2b33d`) y el texto que va encima pasa a oscuro. Así el contraste se mantiene en los dos modos.

### Escalas

| Escala | Valores |
|---|---|
| Espaciado (`--e1`…`--e7`) | 4, 8, 12, 16, 24, 32 y 48 px, siempre múltiplos de 4 |
| Radios (`--r1`…`--r3`) | 6, 10 y 14 px; `--r-pildora` de 999 px |
| Tipografía | 12 (chico), 14 (base), 16 (medio), 20 (grande), 28 (título) y 44 px (gigante). Fuente del sistema (`system-ui`); `ui-monospace` para hex y SQL; cifras con `tabular-nums` |
| Objetivo táctil | `--toque: 44px` (WCAG 2.5.8) |

### Color de cada capa

| Capa | Color |
|---|---|
| Simulación | `#6b5bd6` violeta |
| Datos | `#b0793b` ocre |
| Técnico | `#0b6bcb` azul |
| Público | `#177a45` verde |
| Inversión | `#c8322a` rojo |

## 3. Cómo se ve

### Lanzador (`index.html`)

- Arriba, una portada centrada: el nombre en 34 px y un párrafo de hasta 64 caracteres por línea.
- Debajo, una rejilla de tarjetas «ventana», una por capa. Cada tarjeta tiene:
  - un borde superior de 5 px con el color de la capa;
  - un icono grande (⚙, 🗄, 🗺, 🚦, 📈);
  - el rótulo «CAPA N · PÚBLICO» en mayúsculas y en el color de la capa;
  - el título, una descripción de dos líneas y dos botones: «Abrir en ventana nueva» y «Abrir aquí».

### Cabecera común (`comun/cabecera.js`)

Mide 60 px de alto y queda fija arriba. Lleva, de izquierda a derecha:

- la franja del color de la capa y el logo (olas y flecha, en blanco sobre el acento);
- el nombre «Vigía Quebrada», con la pastilla «Capa N» y el título de la vista debajo;
- la pastilla del público («Operadores y técnicos»);
- el indicador de conexión: un punto verde con «En vivo», o «Reconectando…»;
- el reloj del escenario: la hora en 20 px y debajo «fecha · ×60 · en pausa»;
- los botones de sonido 🔇 y de tema ◐.

### Capas

| Capa | Estructura | Componentes que la caracterizan |
|---|---|---|
| Simulación | Lista de nodos a la izquierda (300 px, con buscador) y escena a la derecha | Barra de control fija (pausa, velocidad, progreso), dibujo SVG del equipo con piezas que se apagan y se atenúan, interruptores, «cuello de botella» resaltado en rojo |
| Datos | Página de tablero con pestañas agrupadas (Medallón · Operación y costos · Gobierno del dato) | Etapas del medallón con su cifra, tablas que se desplazan, editor SQL, formularios para subir datos, exportación en 7 formatos |
| Técnico | Mapa a pantalla completa y panel lateral de 400 px con pestañas | Leyenda y controles flotantes sobre el mapa, anillo rojo pulsante en una alerta, enlaces que fluyen (línea punteada animada), situaciones que se pueden provocar |
| Público | Una columna angosta (920 px) y texto más grande (16 px, con opción de 19) | **Semáforo gigante** a todo color con un icono de 64 px, «¿Qué hago?» en pasos numerados, mapa de comunas, quebradas e historia |
| Inversión | Relato vertical por secciones | Cifras gigantes en el color de la capa, pitch con borde izquierdo, hoja de ruta en 4 columnas y **estilo de impresión** sin cabecera ni mapa |

### Componentes comunes

| Componente | Cómo se ve | Cuándo se usa |
|---|---|---|
| Tarjeta | Fondo de panel, borde de 1 px, radio de 14 px, sombra suave; título en mayúsculas de 11 px y color `--suave` | Agrupar un tema |
| KPI | Cifra de 30 px con números tabulares, etiqueta y nota; borde izquierdo de 5 px verde, amarillo o rojo según el estado | Una cifra que importa |
| Píldora de estado | Fondo del color del estado, texto `--sobre-estado`, icono y texto | Estado de un equipo o una alerta |
| Semáforo | Bloque grande a todo color con un círculo de icono translúcido | Una sola respuesta: ¿hay peligro? |
| Pasos numerados | Círculo con el número en el color de la capa y la acción al lado | Qué hacer |
| Pestañas | Texto gris; la activa en negrita, con subrayado de 3 px del color de la capa | Secciones de una capa |
| Gráfico | SVG propio; ejes en `--borde`, rótulos en `--tenue`, umbrales punteados y bandas translúcidas | Series de nivel, lluvia y costos |
| Estado vacío | «**Título**» y una instrucción, centrados | Cuando falta un dato, dice cómo conseguirlo |
| Guía | Diálogo «Paso N de M» con Anterior y Siguiente, que se cierra con Esc | Recorrido para presentar la capa |

### Movimiento

- Punto «En vivo» que pulsa.
- Flujo punteado en los enlaces que transmiten.
- Anillo que se expande en una alerta roja.

Todo se desactiva con `prefers-reduced-motion`.

## 4. Qué se trae a la app actual y qué no

| Del visor | En la app (Streamlit) |
|---|---|
| Tokens claro y oscuro, escalas | **Se traen igual** (`visualizacion/ui.py → TOKENS`, `.streamlit/config.toml`). El oscuro sigue el tema real de Streamlit |
| Color e identidad por capa, cabecera, lanzador | Se traen: `ui.cabecera()` y `ui.ventana()`. Capa 2 pasa a `#946226`, un ocre más oscuro, para que el texto blanco tenga 5,2:1 |
| Estado con icono y texto, semáforo, pasos, KPI, estado vacío | Se traen: `ui.chip()`, `ui.semaforo()`, `ui.pasos()`, `ui.kpi()` y `ui.sin_datos()` |
| Gráficos con umbrales punteados | `ui.grafico_serie()` (Altair) |
| Guía paso a paso | «Guía de esta vista» en cada capa, más el «Recorrido sugerido para la revisión» en la portada |
| Estilo de impresión | Se trae para todas las páginas: sin barra de Streamlit y con colores exactos |
| Ventanas separadas, sonido, botón ◐ propio | **No se traen.** Streamlit navega por páginas, y el tema se cambia en ⋮ → Settings. El sonido no aplica a un sistema de apoyo a la decisión |
| Capa «Público general» e «Inversionistas» | No hay público general (Ley 21.364: la app no avisa a la población); su lugar lo toma la **capa 4, resumen para la autoridad**. «Inversionistas» pasa a **Costos y gasto** |
