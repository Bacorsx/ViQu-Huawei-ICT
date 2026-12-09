# 05 · Manual de usuario

Parte de la [documentación de ingeniería de software](../INGENIERIA_SOFTWARE.md) de ViQu-Huawei.

> **Antes de usar ViQu-Huawei.** Es un sistema de apoyo a la decisión para el COGRID y SENAPRED. No avisa a la población ni
> ordena evacuar: sugiere el protocolo y la autoridad decide. Hoy los sensores son **simulados** (TRL 3): cuando hay
> una corrida, la pantalla lleva la franja morada «SIMULACIÓN · DATOS SIMULADOS, NO REALES». El pronóstico de borde es
> experimental: complementa el semáforo, que lo deciden las reglas del gateway.

## 1. Abrir ViQu-Huawei

| Sistema | Cómo |
|---|---|
| Primera vez en un equipo | Instalar: **`Instalar ViQu-Huawei.cmd`** (Windows) o **`./instalar_huawei.sh`** (Linux), en la raíz del repositorio. , que instala ViQu. Ver [INSTALACION.md](../../INSTALACION.md) |
| Windows | Doble clic en **`Abrir ViQu-Huawei.exe`** |
| Linux | **`./abrir_huawei.sh`** |
| Sin ventana propia | `python -m lanzador.iniciador --navegador` abre el iniciador en Edge o Chrome |
| Navegador, con el servidor ya iniciado | `http://127.0.0.1:8000` |

Se abre el **iniciador**: la ventana desde la que se prepara y se enciende todo.

## 2. El iniciador

El iniciador muestra tarjetas con el estado de cada parte. Verde es listo; si algo falta, la tarjeta dice qué hacer.

| Tarjeta | Qué muestra | Qué se hace ahí |
|---|---|---|
| Base de datos | Si PostgreSQL responde y la base `viqu_huawei` existe | — |
| Modelo entrenado | Versión vigente y si hay datos nuevos | — |
| Datos del terreno | Geometría de la quebrada y de la red | — |
| Preparar | — | **Preparar la base** (primera vez) y **Revisar el equipo** |
| Servidor Medallón | Si el servidor está corriendo | **Iniciar servidor** · **Abrir en el navegador** |
| Terreno simulado | La corrida en curso y su avance | **Iniciar corrida**, **Detener**, **Reanudar**, **Reiniciar corrida**, velocidad |
| Abrir el visualizador | — | Abre cada vista por rol en su propia ventana y el **Modo feria** |
| Publicar en Internet | Estado del túnel | Deshabilitado hasta configurar la cuenta (ver [PUBLICACION.md](../PUBLICACION.md)) |

### 2.1 Primera vez

1. Pulsar **Preparar la base**. Carga la historia, el modelo ya entrenado y el modelo de borde desde `paquete/`. No
   entrena nada.
2. Pulsar **Iniciar servidor**.
3. Elegir una vista en **Abrir el visualizador**.

### 2.2 Simular el terreno

En **Terreno simulado** se elige el modo y se pulsa **Iniciar corrida**:

| Modo | Qué reproduce |
|---|---|
| Escenario | Una tormenta sintética de práctica |
| 1:1 con CEAZA | La lluvia real de las estaciones CEAZA-Met, día por día |
| Catástrofe documentada | Un evento real con fuente (por ejemplo, Santa Gracia, julio de 2026) |

- **Velocidad:** de ×0,5 a ×600, o pausa, sin reiniciar la corrida.
- **Probar el respaldo satelital:** el interruptor «4G del gateway» corta el enlace. El camino pasa a
  «4G cortado → respaldo satelital», llegan solo los cambios de alerta y un resumen cada 15 min, y la cola del gateway
  crece. Al reponerlo, la cola se vacía.
- **Fase de despliegue:** cambia entre piloto, zona y red compartida.

### 2.3 Cerrar y apagar

Cerrar el iniciador **no** apaga el servidor: las vistas abiertas siguen funcionando. Para apagar todo se usa
**Apagar ViQu** o `python -m lanzador.servicio detener`.

## 3. Entrar al visualizador

La portada pregunta **«Elige tu vista»**.

- **En el propio equipo, sin usuarios creados (modo prototipo):** se elige el rol, se escribe un nombre (opcional) y
  se pulsa **Entrar**. La portada muestra qué vistas ve cada rol.
- **Con usuarios creados, o desde fuera del equipo:** usuario y clave, y **Ingresar**. Tras 5 intentos fallidos el
  ingreso se bloquea 15 minutos. La sesión dura 12 horas.

## 4. La barra de mando

Está arriba en todas las vistas.

| Elemento | Qué indica |
|---|---|
| Ámbito | Región → comuna → quebrada |
| Vista por rol | Cambia de vista |
| Último dato consolidado por el servidor | Hora del dato y su edad |
| «DATO VIEJO · hace N» | El dato supera 2 ciclos: **el valor no es actual** |
| Control de velocidad | Solo durante una simulación y desde el propio equipo |
| «⋯» Más opciones | Datos secundarios, **Modo día** o **Modo noche**, **English (jurado)** / **Español** y **Salir** (cierra la sesión) |

**Colores de la severidad.** Siempre van con ícono y texto.

| Estado | Nomenclatura SENAPRED | Qué significa |
|---|---|---|
| Verde | Sin alerta | Normal |
| Amarillo | Alerta temprana preventiva | Vigilar la quebrada y verificar los sensores |
| Rojo | Alerta roja | Informar al encargado comunal de emergencias (COGRID) |
| Rojo sin confirmar | Alerta roja (sin confirmar) | Señal de rojo sin evidencia que la respalde: verificar el sensor antes de escalar |
| Gris | Sin dato | No hay dato confiable. **No es verde**: no se afirma ningún estado |

## 5. Vistas por rol

Cada rol ve solo su área; el Tesista ve todas, en solo lectura.

| Rol | Vistas |
|---|---|
| Jefatura | Jefatura, COGRID y Gestión |
| COGRID | COGRID y Jefatura |
| Científico | Científico |
| Analista | Analista |
| Tesista | Todas, en solo lectura (no registra en el acta ni guarda escenarios) |

### 5.1 Jefatura · «¿Hay que actuar?»

- Estado general de la quebrada con la nomenclatura SENAPRED.
- Tasa máxima de ascenso y tiempo estimado de llegada al punto de impacto más cercano.
- **Previsión del modelo** a 15, 30, 60 y 120 minutos.
- **Protocolo del COGRID** y **Origen y enlace** (servidor local o nube, enlace troncal, isoterma 0 °C), plegados.

Uso típico: mirar el estado y la previsión; si hay alerta, abrir el protocolo y registrar la decisión.

### 5.2 COGRID · «¿Dónde y cómo evoluciona?»

- **Franja de decisión** (arriba): una fila por estación con **AHORA** (lo observado) y lo previsto a **15, 30 y
  60 min**; 120 min solo como tendencia. Si una estación calló, dice en grande «SIN SEÑAL desde HH:MM» y conserva el
  último estado: puede ser el sensor arrastrado por el aluvión.
- **Pantalla del gateway** (compacta, bajo la franja): el semáforo que decidió el gateway, su pronóstico de borde y la
  explicación. Solo aparece si el gateway publica algo.

- **Mapa operativo.** Cada estación muestra en el centro el estado observado y en el anillo el previsto por el
  modelo. Las bajadas de cerro y los tramos del cauce toman el color de su estación.
- **Capas** (plegadas): cauce por tramo, bajadas, puntos de impacto, estaciones CEAZA y enlaces.
- **Detalle por estación:** se abre al tocar una estación.
- **Protocolo sugerido** y **Acta firmada:** se elige la acción, se escribe una nota y se pulsa **Registrar**. Cada
  línea queda con usuario, rol y hora, y no se puede alterar sin que se note.
- **Línea de tiempo · últimas 24 h.**

### 5.3 Científico · «¿Qué está pasando físicamente?»

- **Nivel (cm)** con umbrales y previsión a 15–120 min, y **Lluvia (mm cada 5 min)**, sincronizados.
- Con **Agregar** se suman **Tasa de ascenso Δh/Δt (cm/min)** y **Saturación del suelo (%)**.
- **Ventana** de tiempo y comparación aguas arriba frente a aguas abajo.
- **Perfil longitudinal · cabecera → descarga**, con las estaciones, los puntos de impacto y el frente estimado.
- Tipo de evento esperado por la razón de Melton.
- **Pronóstico en el borde (Huawei · Ascend):** motor en uso (Ascend, CPU o numpy), formatos exportados, latencia de
  inferencia y de explicación, validación por eventos con su IC 95 % y los perfiles de sitio (quebrada y maquetas).

### 5.4 Analista · «¿Se puede confiar en el dato?»

Organizada en cinco pestañas:

- **Fuentes:** estado real de cada una (en vivo, referencia, caída o sin configurar). DGA, DMC y SENAPRED aparecen
  como referencia: no hay conector fingido.
- **Simulación en vivo:** se elige un equipo (cada sensor, cada repetidor, el gateway o la central) y se ve su dibujo
  (cómo está montado, por qué bus se conecta cada pieza, el agua del cauce al nivel real y la lluvia cayendo), sus
  datos ordenados (identidad, energía, radio, medición y estado en el gateway) y el gráfico de niveles: el real del
  simulador, la lectura cruda que llegó a Plata y la estimación de Kalman, con los umbrales. Arriba, la corrida
  (modo, situación, velocidad, hora del escenario y avance) y el terreno (suelo, isoterma, cauce y fallas). Se
  actualiza cada 2 s. Es de solo lectura: la corrida se inicia y se controla desde el iniciador.
- **Transporte y calidad:**
  - campo LoRa · Reticulum (RSSI, latencia p50 y p95, batería por nodo) y troncal Internet o Iridium, con la cola del
    gateway;
  - brechas, flags de las tramas y cuarentena del gateway.
- **Auditoría Bronce → Plata → Oro:** tabla con cada lectura y su origen, que se ordena y se exporta en **CSV**, y la
  trazabilidad de una misma trama por las tres capas.
- **Accesos:** quién consultó qué. Si una línea del registro se altera, aparece como «alterado».

### 5.5 Tesista · «¿Qué hace cada parte?»

Dos áreas, en solo lectura:

**Monitoreo y análisis** (red, equipos, trama y camino del dato):

- **Camino del dato:** el diagrama de toda la app en funcionamiento, del escenario simulado a las vistas por rol
  (escenario → nodos → aire LoRa/Reticulum → gateway → troncal 4G/Iridium → Bronce → Plata → Oro → modelo → API y SSE
  → vistas). Cada etapa muestra sus métricas del momento y su salud (en orden, revisar, falla o sin corrida); mientras
  hay corrida, los paquetes viajan por las flechas. Al tocar una etapa se ve qué hace y en qué archivo está. Abajo:
  - el **modelo de monitoreo**: indicadores (entrega en el aire, rechazos por MAC o seq, cola hacia la central, edad
    del último dato, ciclo de la central y cálculo de `/estado`) frente a su meta;
  - el **recorrido de la última trama**, etapa por etapa, con la demora desde la medición;
  - el diagrama de **procesos** de la app (terreno, cola, central, PostgreSQL, servicio y navegador).
- **Simulación en vivo:** la misma del Analista.
- **Topología:** esquema lógico de la red de la fase (rutas principal y de respaldo, entrega y RSSI medidos en el
  gateway), perfil de terreno de cada enlace con la línea de vista y la zona de Fresnel, tabla de equipos y rutas, y
  la pila de comunicación con los parámetros de radio.
- **Manual de trama:** el mapa de los 24 bytes y `docs/TRAMA.md` completo.
- **Decodificar trama:** se elige una trama recibida (o se pega una en hexadecimal) y se desarma byte a byte, con sus
  flags y la verificación del MAC con la clave del nodo.
- **Conexiones de equipos:** los esquemas del sensor, el repetidor y el gateway, las piezas con su precio y vida útil,
  y `docs/HARDWARE.md`.

**Cómo funciona por dentro:**

- **Simulación (procesos):** procesos, reloj, nodos simulados, contadores del gateway y la trama de 24 B decodificada byte a
  byte.
- **Medallón:** tablas Bronce, Plata y Oro, tiempos del ciclo y modelo vigente.
- **Visualización:** servicio, contrato, peso de `/estado`, archivos del build y seguridad del acceso.

### 5.6 Gestión (Jefatura; Tesista en solo lectura)

- **Costos y mantención:** lista de materiales, costo por equipo y recambios.
- **Beneficio:** costo por habitante protegido (Censo 2024 del INE) y por activo crítico. No monetiza pérdidas
  evitadas.
- **Calculadora:** costos a 1, 3, 5 y 10 años. Se pueden modificar y agregar partes y nodos por quebrada, comuna y
  fase, y guardar escenarios.

Más detalle en [GESTION.md](../GESTION.md).

### 5.7 Modo feria

Tres escenarios grabados (normal, intermedio y catastrófico) que funcionan **sin servidor**. Se abre desde la
portada (**Abrir modo feria**), desde el iniciador o abriendo `frontend/dist/index.html`. Lleva la franja naranja
«DEMO». El control de velocidad maneja la reproducción y **Reiniciar** vuelve al principio.

**Pitch de 5 minutos.** El botón **Pitch** recorre normal → intermedio → catastrófico, unos 30 s cada uno, con el
guion en pantalla. Con **English (jurado)** en el menú «⋯», la feria y el guion quedan en inglés.

### 5.8 Pantalla del gateway (`#/gateway`)

Pantalla completa pensada para la pantalla de 7" del kit de la maqueta: semáforo, pronóstico de borde con su
explicación y la probabilidad del umbral regional de lluvia con la isoterma usada. En el propio equipo se ve sin
iniciar sesión; desde otro equipo pide usuario. Solo presenta lo que publica el gateway.

En el gateway real, el semáforo también puede encenderse en LEDs (`VIQU_SEMAFORO`: GPIO de la Orange Pi, una placa por
USB o la consola). Ver [PROTOTIPO_Y_MAQUETA.md](../PROTOTIPO_Y_MAQUETA.md).

## 6. Tareas del administrador

Se hacen en una terminal, dentro de `ViQu-Huawei/`.

| Tarea | Comando |
|---|---|
| Crear un usuario | `python -m comun.usuarios crear` |
| Crear una clave de la API pública | `python -m comun.claves crear "Institución" --limite 120` (la clave se muestra una sola vez) |
| Listar o revocar claves | `python -m comun.claves listar` · `python -m comun.claves revocar <id>` |
| Estado del servicio | `python -m lanzador.servicio estado` |
| Revisar el equipo | `python -m lanzador.verificar` |
| Registrar un nodo nuevo | `python -m gateway.aprovisionar` |
| Estado del túnel | `python -m lanzador.tunel estado` |
| Probar el pronóstico de borde | `python -m herramientas.demo_borde` |
| Medir la latencia del borde | `python -m herramientas.benchmark_borde` |
| Repetir la validación anidada | `python -m central.modelo_borde --anidada --datos paquete/datos/borde_export/borde_entrenamiento.parquet` |

## 7. Problemas frecuentes

| Qué pasa | Causa probable | Qué hacer |
|---|---|---|
| Las estaciones salen grises | No hay corrida ni datos recientes | Iniciar una corrida en el iniciador |
| «DATO VIEJO · hace N» | La simulación está detenida o pausada, o se cayó el enlace | Revisar «Terreno simulado» y el enlace troncal |
| El mapa no carga el fondo | Sin Internet | El sombreado propio y las capas siguen funcionando |
| «Demasiados intentos fallidos» | 5 claves incorrectas | Esperar 15 minutos |
| No aparece Gestión | El rol no es Jefatura ni Tesista | Entrar con uno de esos roles |
| «Abrir ViQu-Huawei.exe» no abre | ViQu-Huawei no está instalado en ese equipo | Ejecutar `Instalar ViQu-Huawei.cmd` (raíz del repositorio) |
| La tarjeta del borde dice «numpy» | No hay MindSpore Lite ni NPU en este equipo | Es lo esperado fuera de la placa: el resultado es el mismo |
| La pantalla del gateway está vacía | El gateway no ha publicado nada | Iniciar una corrida o el gateway |
| La base no responde | El servicio de PostgreSQL está detenido | Windows: iniciar el servicio `postgresql-17`. Linux: `sudo systemctl start postgresql` |
| La vista vuelve sola a la portada | La sesión venció (dura 12 h) o se cerró | Volver a entrar |
| «Esta vista es para: …» | El rol no tiene acceso a esa vista | Entrar con el rol indicado |
| Desde otro equipo pide usuario | Es lo esperado | El modo prototipo solo funciona en el propio equipo |

Errores al instalar o al abrir por primera vez (programas que faltan, PostgreSQL, permisos):
[INSTALACION.md, «Si algo falla»](../../INSTALACION.md#si-algo-falla).

## 8. Glosario breve

| Término | Significado |
|---|---|
| COGRID | Comité para la Gestión del Riesgo de Desastres |
| Tiempo de llegada (ETA) | Minutos estimados hasta que la onda llegue a un punto de impacto. Es una estimación con celeridad supuesta de 5 m/s (hasta medirla en terreno) |
| Punto de impacto | Poblado, vado, puente, camino o infraestructura cerca del cauce (OpenStreetMap) |
| Previsión | Nivel proyectado por el modelo, con su banda |
| Troncal | Enlace del gateway al servidor: Internet o Iridium |
| Medallón | Capas Bronce (crudo), Plata (validado) y Oro (consolidado) |
| Borde | El gateway en terreno. El pronóstico de borde corre ahí, con MindSpore Lite en Ascend o en CPU |
| Pérdida de señal | Un sensor que deja de transmitir. Con riesgo vigente se trata como rojo: puede ser el sensor arrastrado |
| Perfil de sitio | Escalas y calibración que permiten usar el mismo modelo en la quebrada y en una maqueta |

El glosario completo está en [DICCIONARIO.md](../DICCIONARIO.md).
