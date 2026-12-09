# Red LoRa/Reticulum con el relieve real: gateway en Cerro Grande, repetidores, red compartida y respaldo satelital

Etapa 15 del Plan 2027. Antes el gateway estaba en el techo de INACAP y los sensores de Santa Gracia llegaban por un
repetidor en el Cerro Los Loros. El senior de negocios advirtió que esa red no funcionaba, y el perfil de terreno le
dio la razón: solo 1 de 5 enlaces tenía línea de vista. Ahora:

- el **gateway** queda en **Cerro Grande** (513 m, junto a la estación CEAZA-Met CGR), con vista a varias quebradas;
- **INACAP** queda como **central** (servidor, base y app);
- los **repetidores** los elige un programa con el relieve real, en vez de suponerlos;
- el gateway tiene un **respaldo satelital** (Iridium SBD) para cuando cae el 4G, como CEAZA en sus nodos clave.

> Es una estimación de escritorio. El relieve de 30 m suaviza las crestas y no ve vegetación ni construcciones.
> Cada enlace se confirma midiendo RSSI y SNR en terreno (TRL 5). Usar Cerro Grande requiere un acuerdo con CEAZA.

## 1. Cómo se calcula un enlace (`comun/enlace_lora.py`)

```
RSSI   = P_tx + G_tx + G_rx − cables − [pérdida en espacio libre(d) + pérdida por terreno]
SNR    = RSSI − piso de ruido (−174 dBm/Hz + 10·log10(125 kHz) + 6 dB)
margen = SNR − límite de demodulación del SF (SF10: −15 dB → sensibilidad ≈ −132 dBm)
```

- **Pérdida por terreno:** método de Deygout (ITU-R P.526), con el obstáculo principal y uno a cada lado.
  - Se calcula sobre el perfil del relieve **Copernicus GLO-30**, con curvatura terrestre k = 4/3.
  - Es más conservador que el filo de cuchillo único de antes: en una quebrada encajonada la señal cruza varias lomas.
- **Supuestos** (`config.LORA`, `config.RED`):
  - SF10, 125 kHz, 17 dBm;
  - antenas de 3 dBi en los sensores (poste de 3 m) y de 5 dBi en repetidores y gateway (mástil de 6 m), dentro del
    tope SUBTEL de 5 dBi;
  - 0,5 dB de cable por lado.
- Un salto se da por **cerrado** con margen **≥ 10 dB**.
- Cada sensor debe llegar al gateway en **≤ 3 saltos**. Los sensores no retransmiten.

## 2. Cómo se eligen los repetidores (`herramientas/planificar_red.py`)

1. **Candidatos:**
   - las cumbres del relieve (máximos locales cada 300 m);
   - los cerros con nombre de OpenStreetMap, a ≤ 15 km de algún sensor.
2. **Búsqueda voraz:**
   - se agrega el repetidor (o el par de repetidores) que conecta más sensores nuevos;
   - si ninguno sirve, se propone un gateway adicional con enlace satelital en la cumbre que ve más sensores.
3. **Respaldo:** cada sensor recibe además un **segundo camino** que no comparte el primer salto con el principal.
   - Una alerta temprana no puede depender de un solo enlace.
   - En la simulación, si la ruta principal falla en un envío, la trama prueba la de respaldo, como hace Reticulum
     con otra ruta conocida.

```powershell
python -m herramientas.planificar_red --fase piloto   # → visualizacion/geo/red_piloto.json (la usa la simulación)
python -m herramientas.planificar_red --fase zona     # → visualizacion/geo/red_zona.json
```

La simulación usa la fase de la variable `EDGE_RED` (`piloto` por defecto). Para simular la zona:
`set EDGE_RED=zona` (Windows) o `export EDGE_RED=zona` (Linux) antes de abrir la app.

Leer las teselas GLO-30 requiere `tifffile` e `imagecodecs`. Son dependencias **solo de esta herramienta**: la app y la
simulación leen el JSON ya calculado, que va en el repositorio. Las teselas se descargan a `datos/geo/glo30/` con su
SHA-256 y atribución (`procedencia.json`).

## 3. Resultado

### Fase piloto (Quebrada Santa Gracia)

| Sensor | Ruta principal | Margen | Respaldo | Margen |
|---|---|---|---|---|
| N01 cabecera (Valle Lambert, 180 m) | directo a Cerro Grande, 13,7 km | 40,4 dB (casi rasante: pérdida por terreno 1,2 dB) | por N02 Cerro Rosario (581 m) | 42,9 dB |
| N03 salida (Islón, 88 m) | directo a Cerro Grande, 7,1 km | 20,7 dB (una loma tapa 16 m: 26,6 dB por difracción) | por N02 Cerro Rosario | 32,7 dB |

**Lectura:**
- Desde Cerro Grande, el modelo sí alcanza los dos sensores. Desde INACAP no los alcanzaba.
- N01 llega casi rasante y N03 por difracción: en terreno pueden quedar por debajo. Por eso el repetidor en el
  Cerro Rosario da a ambos un segundo camino, con más margen.

### Fase zona (Santa Gracia + Marquesa + de Talca + El Arrayán)

- **Cobertura:** los 8 sensores llegan al mismo gateway de Cerro Grande, en 1 a 3 saltos, con 7 repetidores (N02, N04
  a N09).
- **Respaldo:** 7 de los 8 sensores tienen camino de respaldo.
- **Márgenes:** los más justos son N11 (Marquesa cabecera, 11,3 dB) y N13 (de Talca cabecera, 11,9 dB por el
  respaldo).
- **Advertencias:**
  - en las otras quebradas la ubicación de los sensores es **ilustrativa**: salida = punto más bajo del cauce de OSM;
    cabecera = punto del cauce a ~7 km;
  - varias cumbres elegidas superan los 1.000 m, y el planificador **no considera el acceso** (caminos, propiedad,
    energía);
  - el paso siguiente es filtrar los candidatos por acceso (huellas de OSM) y confirmar con visitas.

### Fase red compartida (zona + clientes privados)

- **Qué agrega:** a los 8 sensores de la zona les suma un sensor de cada cliente privado de `config.CLIENTES`:
  - Quebrada Martínez, «Cliente privado A», infraestructura vial;
  - Estero El Culebrón, «Cliente privado B», instalación industrial.
- **Son ilustrativos:** muestran el modelo de red compartida, no acuerdos existentes. Cada sensor está sobre el cauce
  OSM de su quebrada, a 3 y 2 km de la salida.
- **Resultado:** los 10 sensores llegan al gateway de Cerro Grande, con 9 repetidores y en 1 a 3 saltos, y todos tienen
  respaldo. Los privados llegan con ≈ 40 dB de margen.
- **El caso más justo:** Marquesa cabecera, con 10,0 dB.
- **Por qué la red cambia:** la búsqueda es voraz y los candidatos dependen de la caja de los sensores. Por eso la red
  de esta fase no es la de la zona más dos equipos: se recalcula entera.

**Modelo de negocio que demuestra:**
- un gateway en un cerro con vista amplia y unos pocos repetidores dan servicio a varias quebradas;
- un privado que debe vigilar una quebrada cercana paga sus sensores y el servicio, y comparte la infraestructura;
- cada cliente privado ve solo sus sensores (`comun/usuarios.ve_sensor`, rol «empresa»). El COGRID ve todos, porque
  una crecida en la quebrada de un privado también es riesgo público.

### Cambiar de fase

- **En la app:** Red y equipos → Topología → «Fase de la red» (`visualizacion/fase.py`). En consola:
  `python -m simulacion.control fase <piloto|zona|compartida>`.
- **Qué hace:**
  - guarda la fase en `datos/fase_red.json`;
  - detiene la simulación en vivo si corría, porque sus procesos usan la red anterior;
  - recarga la configuración sin reiniciar la app.
- **Variable `EDGE_RED`:** si está definida, fija la fase. Las pruebas la fijan en «piloto».
- **Historia de entrenamiento:** sigue siendo la del piloto. En las otras fases, los sensores nuevos muestran «sin
  dato» hasta que se inicia la simulación en vivo.

## 4. Respaldo satelital del gateway (`gateway/enlace.py`)

| Camino | Qué viaja | Cuándo |
|---|---|---|
| 4G (principal) | La cola completa de tramas (almacenar y reenviar, `gateway/reenvio.py`) | Siempre que haya 4G |
| Satélite Iridium SBD (respaldo) | Mensajes de hasta 340 B: cada cambio de alerta al instante y un resumen de todos los sensores cada 15 min | Con el 4G caído |

- **Formato:**
  - cabecera de 6 B (versión, tipo, hora);
  - 7 B por sensor (id, estado del semáforo, nivel, lluvia, batería);
  - caben 47 sensores en un mensaje; el resumen del piloto pesa 20 B.
- **Al volver el 4G:** las tramas completas que esperaban en la cola llegan a la central, sin perder ni duplicar nada.
- **En la app** (capa 1 → gateway):
  - interruptores «4G a la central» y «Respaldo satelital»;
  - el camino activo (4G / satélite / sin enlace);
  - los mensajes enviados y el último mensaje decodificado.
- **Costo:** el módem, la antena y el plan quedan **a cotizar** (`config.SATELITE`), sin precios inventados.

## 5. Pruebas

- **`pruebas/test_red_lora.py`:**
  - presupuesto en espacio libre;
  - perfil plano frente a cresta;
  - el planificador agrega el repetidor que salva una cordillera sintética;
  - un sensor sin camino queda sin cobertura;
  - la red del piloto cumple ≤ 3 saltos y ≥ 10 dB;
  - mensaje satelital de ida y vuelta, con el límite de 340 B;
  - disponibilidad del satélite.
- **`pruebas/test_en_vivo.py`:**
  - apagar el repetidor no deja mudo a ningún sensor;
  - la ruta de respaldo funciona.
- **Prueba en vivo** (2026-11-12):
  - al cortar el 4G, el camino pasa a «satélite» y salen 5 resúmenes de 20 B en 70 s reales (×60);
  - al volver el 4G, la cola se vacía.
