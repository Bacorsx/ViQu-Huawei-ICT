# Hardware de los nodos: sensores, energía y conexiones

Equipos del prototipo (informe §2.2 OE1, con los sensores elegidos en el diagnóstico pp. 5–7): **2 nodos sensores**,
**1 repetidor** y **1 gateway**. Los nodos y el repetidor solo transmiten tramas LoRa sobre Reticulum
([RETICULUM.md](RETICULUM.md)). El gateway es el único equipo con enlace alternativo hacia la central.

> **Estado.** El firmware compila en sus 4 variantes (`pio run`; verificado el 2026-12-07) y la lógica corre en la
> simulación del PC, pero **nada de esto se ha probado todavía en una placa**. Los pines son una propuesta que evita
> los ocupados por la radio, la PMU y el GPS. Antes de cablear, verificarlos con el esquemático de la revisión exacta
> de la placa. Los pasos de banco están en la sección 6.

## 1. Nodo sensor

| Función | Componente | Interfaz | Rol según el diagnóstico |
|---|---|---|---|
| Placa | LilyGO T-Beam Supreme (ESP32-S3 + SX1262 + AXP2101 + GPS) | — | base del informe |
| **Nivel principal** | **Radar HLK-LD2413** (24 GHz FMCW, 0,15–10 m, ±3 mm, haz ±12°) | UART 115200 | sin contacto, no le afectan la temperatura ni la espuma (p. 6) |
| Nivel de respaldo | JSN-SR04T (ultrasónico impermeable, 0,2–6 m) | TRIG/ECHO | solo cuando el radar no da eco (`FLAG_NIVEL_RESPALDO`) |
| Temperatura | **DS18B20** (obligatorio, sumergible, junto al JSN) | 1-Wire | compensa la velocidad del sonido del respaldo (p. 6) |
| Lluvia | Pluviómetro de balancín de 0,2 mm por pulso (reed) | GPIO + `EXT_INT` | |
| Flujo de detritos | **Cable de ruptura** (lazo cerrado en el cauce) | GPIO + `EXT_INT` | sacrificable, detección mecánica (p. 7) |
| Vibración del suelo | **Geófono SM-24** | ADS1115 A0–A1 (diferencial) | llega antes que el frente (p. 7) |
| Humedad del suelo | **SEN0193** (capacitivo, bordes con epoxi, calibrado por sitio) | ADS1115 A2 | el ADS1115 corrige el ADC no lineal del ESP32 (p. 7) |
| Conversor | ADS1115 (16 bits, dirección 0x48) | I²C | |
| **Energía en reposo** | **Placa powerTimer** (jfm92: RV-3028-C7 + corte con P-MOSFET AO3401A, ~50 nA) | I²C + `PWR_OFF` + `EXT_INT` | «de miliamperes a nanoamperes» (p. 7) |
| Batería | LiFePO4 3,2 V, 1 × 32650 de 6 Ah, con controlador solar MPPT con protección térmica | — | > 2.000 ciclos, sin riesgo térmico en caja cerrada al sol (p. 17) |
| Panel | 6 W | — | |
| Caja | Policarbonato inyectado IP67 con prensaestopas. ASA impreso solo en soportes internos | — | sin PLA/PETG a la intemperie (p. 17). **Nodo V2:** el equipo decidió piezas exteriores de PLA con pintura UV, a validar en los sectores de resistencia ([NODO_V2.md](NODO_V2.md) §6) |

### Conexiones propuestas (T-Beam Supreme)

| Señal | GPIO | Conexión | Notas |
|---|---:|---|---|
| Radar OT1 (TX) | 2 | → RX del ESP32 (UART2) | 3,3 V |
| Radar RX | 3 | ← TX del ESP32 | GPIO de arranque: solo salida tras el arranque |
| Radar 3V3 / GND | — | 3V3 conmutado del nodo | 16–23 mA mientras mide (manual, tabla 9-1) |
| JSN TRIG / ECHO | 14 / 15 | | ECHO por divisor si el módulo va a 5 V |
| DS18B20 DQ | 38 | + 4,7 kΩ a 3,3 V | |
| Pluviómetro | 16 | reed entre el **VIN de la powerTimer** (siempre alimentado) y: diodo → `EXT_INT`; 10 kΩ → GPIO 16 | activo en alto: un pulso despierta al nodo apagado y se cuenta en deep sleep |
| Cable de ruptura | 21 | lazo a GND; pull-up de **10 MΩ** al VIN de la powerTimer; **capacitor de 100 nF** + diodo → `EXT_INT` | cortado = alto. Con el lazo cerrado consume 0,3 µA (1 MΩ serían 3,3 µA, más que la propia powerTimer) |
| ADS1115 SDA / SCL | 42 / 41 | bus I²C de la PMU | ADDR a GND (0x48) |
| powerTimer SDA / SCL | 42 / 41 | mismo bus (RV-3028-C7 en 0x52) | pull-ups al VIN o al VOUT, según la nota del esquemático |
| powerTimer `PWR_OFF` | 39 | ← GPIO del ESP32 (alto = cortar) | en el esquemático aparece como `LATCHRST`: confirmar en el netlist |
| powerTimer VIN / VOUT | — | batería → VIN; VOUT → entrada de batería del T-Beam | pasa la tensión sin regular (1,1–5,5 V) |

Pines ocupados en el Supreme, que no se usan: radio SX1262 (1, 4, 5, 10–13), PMU (41, 42 como I²C compartido),
GPS (8, 9). La versión anterior del firmware ponía el comparador del geófono en el GPIO 4, que es el BUSY de la
radio: se eliminó.

## 2. Cómo funciona la powerTimer en el ciclo

> **Nodo V2 (placa propia):** la powerTimer deja de ser necesaria. Compensaba el reposo alto del T-Beam (~0,6 mA); con
> la placa propia (~20 µA) la diferencia es ~1 % del consumo diario. Se conserva el RTC RV-3028-C7 soldado en la placa.
> Detalle y cálculo en [NODO_V2.md](NODO_V2.md) §3. Esta sección vale para los prototipos de banco con T-Beam.

La placa **powerTimer** (repositorio jfm92/powerTimer) es un interruptor de alimentación con retención. Su RTC
RV-3028-C7 la enciende y el MCU la apaga. Se maneja con la librería **constiko/RV-3028_C7-Arduino_Library v2.1.0
(MIT)**, no con la de jfm92: su propio README advierte que «las funciones del temporizador no funcionan
correctamente». La powerTimer no publica licencia, así que se usa y se cita, pero sus archivos de PCB no se copian
al repositorio.

```
 apagado (~50 nA) ──RTC cumple la cuenta──┐
                  ──EXT_INT (lluvia/cable)─┤→ enciende → ESP32 arranca → lee la causa en el RTC → mide → envía
                  ──botón─────────────────┘                                                         │
        ┌──────── seco: programa la cuenta del RTC (5 min) y levanta PWR_OFF ←──────────────────────┤
        └──────── modo rápido: deep sleep alimentado (1 min) y el pluviómetro cuenta pulsos ←───────┘
```

`HalEsp32` (`firmware/lib/hal_esp32/HalEsp32.cpp`), paso a paso:
1. **Lo primero**: deja `PWR_OFF` en bajo para que la placa no se corte mientras trabaja.
2. `rtc.begin(Wire, true, true, true, false)`. El último `false` evita borrar el registro de estado, donde está la
   marca de la cuenta regresiva (`readTimerInterruptFlag()`): marca puesta = despertó el temporizador
   (`DESPERTAR_CICLO`); sin marca = `EXT_INT` o el botón (`DESPERTAR_EXTERNO` → `FLAG_DESPERTAR_EXT`).
3. `rtc.clearInterrupts()`. Si no, la salida INT del RTC seguiría activa y la retención no se soltaría.
4. La hora sale del RTC (`getUNIX()`), que la conserva con el nodo apagado. El GPS la corrige cada 24 h
   (`setUNIX()`).
5. Si despertó por `EXT_INT` y el cable está entero, fue un pulso del pluviómetro: se cuenta.
6. Al terminar: `setTimer(false, 1, segundos, true, true)` (cuenta regresiva a 1 Hz, hasta 4095 s; más larga, con
   la frecuencia 60000 = 1/60 Hz) y `PWR_OFF` en alto. Si la energía no se corta (sin powerTimer o conectado por
   USB), sigue con deep sleep.

Lo que se pierde al cortar la energía y dónde se guarda:

| Dato | Dónde |
|---|---|
| Estado del nodo (mediana, modo rápido, cola de tramas pendientes) | NVS del ESP32 (`guardar_estado`), en cada ciclo |
| Reserva del `seq` | NVS (`reserva_seq`), cada 16 tramas. Al arrancar en frío continúa desde ahí y marca `FLAG_REINICIO` |
| Hora | RTC RV-3028-C7 de la powerTimer |
| Rutas e identidad de Reticulum | LittleFS (microReticulum) |
| Configuración del radar | memoria del propio radar; en NVS solo queda la marca de que ya se configuró |

**Modo rápido** (nivel cambiando más de 4 cm, lluvia ≥ 0,2 mm en el intervalo, geófono sobre el amarillo o cable
cortado): durante 30 min el nodo mide cada minuto y **no** corta la energía. Duerme en deep sleep (~0,6 mA) para que el
pluviómetro lo despierte y cuente cada pulso. Con la powerTimer, en seco el consumo en reposo baja de ~0,6 mA a ~50 nA.

**Cable cortado y `EXT_INT`:** el cable queda cortado hasta que lo reponen, y con la conexión directa `EXT_INT`
quedaría en alto para siempre: la retención no se soltaría y el nodo no podría apagarse (cae a deep sleep, ~0,6 mA).
Por eso la línea del cable debe llegar a `EXT_INT` **acoplada por un capacitor** (p. ej. 100 nF con 1 MΩ a GND), así
solo el flanco del corte despierta al nodo, y el GPIO 21 sigue leyendo el nivel. Lo mismo vale si el reed del
pluviómetro queda cerrado. El firmware activa el modo rápido solo en el ciclo en que detecta el corte
(`trip_previo`), no mientras el cable siga cortado.

**Límite conocido:** con el nodo apagado, el geófono no puede despertarlo (el ADS1115 también queda sin energía).
En seco se mide en cada ciclo de 5 min. La anticipación sísmica funciona en modo rápido, que la lluvia activa antes de
que baje un flujo.

## 3. Radar HLK-LD2413

Protocolo del manual de usuario V1.0 de Hi-Link, implementado y probado en `firmware/lib/sensores/` con los ejemplos
del manual (`firmware/pruebas/prueba_sensores.cpp`).

- UART 115200 8N1, 3,3 V. Reporte continuo: `F4 F3 F2 F1 | 04 00 | distancia (float32 LE, mm) | F8 F7 F6 F5`.
  Ejemplo del manual: `FD 3B FE 44` = 2033,87 mm.
- Tras encender, la salida tarda ~2,4 s en llegar al 90 % (reporte cada 160 ms, §9.4). El nodo descarta 2,5 s y
  toma la mediana del segundo siguiente.
- **Calibración del umbral** (§9.5): si no se hizo, el radar reporta 0. Se hace una vez, con el radomo puesto,
  apuntando al cielo abierto, con la herramienta de Hi-Link o con el comando 0x0072.
- Configuración una sola vez (`HalEsp32::configurar_radar`): mínimo 150 mm, máximo = altura de montaje + 30 cm
  (≤ 10.500 mm), reporte cada 160 ms.
- Montaje: antena paralela al agua, sin objetos dentro del haz de ±12°, con un respaldo metálico para el lóbulo
  trasero y lejos de otros radares de 24 GHz.

## 4. Repetidor

T-Beam con el mismo firmware y `ES_REPETIDOR=1`, `TIENE_VIBRACION=0`, `TIENE_POWERTIMER=0`. Sin sensores ni
powerTimer, porque escucha siempre (~22 mA). Batería LiFePO4 de 2 × 32650 (12 Ah) con panel de 10 W y MPPT, en caja
IP67. Va en una ladera o cumbre con línea de vista al gateway y a los dos sensores (perfil de elevación y primera zona
de Fresnel).

## 5. Gateway

Notebook en INACAP para el piloto, o un mini-PC sin ventilador de 5 a 12 W en terreno. Un T-Beam con firmware RNode
conectado por USB (RETICULUM.md §3). Lleva LiFePO4 de respaldo y es el único equipo con enlace a la central
(4G/5G o la red de la sede). Va en un recinto cerrado, porque guarda la clave maestra.

## 6. Puesta en marcha en banco (pendiente)

1. Radar solo, por USB-serie a 115200: ver los reportes `F4 F3 F2 F1…` y calibrar el umbral.
2. `pio run -e sensor_supreme -t upload` sin powerTimer: el nodo debe caer a deep sleep («powerTimer no cortó la
   energía»).
3. Con la powerTimer: medir con un amperímetro el reposo (~50 nA esperados) y comprobar que `PWR_OFF` en alto corta
   la energía. Confirmar el pin en el netlist de KiCad.
4. Pulsos del pluviómetro y corte del cable con el nodo apagado: deben despertarlo (`FLAG_DESPERTAR_EXT`).
5. Cortar la alimentación a mitad de un ciclo y verificar que el `seq` nunca se repite (salta a la reserva y marca
   `FLAG_REINICIO`).
6. Curva de descarga de la LiFePO4 con más de 48 h sin sol (informe §10.3).

## 7. Lista de materiales y costo frente a los topes

Topes fijados por el equipo: **$500.000 por conjunto** (2 nodos sensores + 1 repetidor por quebrada) y **$400.000 por
gateway**. Las piezas importadas más caras están **cotizadas el 2026-11-06** (precio de lista en la tienda indicada en
cada fila); lo importado se calcula como USD × 990 CLP/USD (dólar observado del Banco Central, 26-10-2026) × 1,35 (envío
e IVA). El resto son precios de referencia **a cotizar** en tiendas locales. Fuente única: `central/costos.py`.

**Nodo sensor (uno)**

| Función | Componente | CLP | Vida útil | Precio |
|---|---|---:|---:|---|
| Placa | LilyGO T-Beam Supreme 915 MHz (ESP32-S3 + SX1262 + AXP2101 + GPS) | 80.150 | 6 años | [cotizado: USD 59.97 en Rokland (EE. UU.), 2026-11-06](https://store.rokland.com/products/lilygo-t-beam-supreme-esp32-s3-lora-development-board-sx1262-915mhz-gps-l76k-or-u-blox) |
| Antena | Antena 915 MHz 3 dBi con pigtail SMA | 6.000 | 8 años | referencia |
| Nivel | Radar HLK-LD2413 24 GHz | 24.939 | 6 años | [cotizado: USD 18.66 en OpenELAB (Hi-Link), 2026-11-06](https://openelab.com/products/hilink-hlk-ld2413-level-radar) |
| Nivel (respaldo) | Ultrasónico impermeable JSN-SR04T | 14.234 | 3 años | [cotizado: USD 10.65 en RobotShop, 2026-11-06](https://www.robotshop.com/es/products/waterproof-ultrasonic-ranging-module-jsn-sr04t-20) |
| Temperatura | DS18B20 sumergible con cable de 1 m | 3.500 | 5 años | referencia |
| Lluvia | Pluviómetro de balancín (reed), Misol WH-SP-RG o equivalente | 26.062 | 5 años | [cotizado: USD 19.50 en LaskaKit (Misol WH-SP-RG, € 16,93 sin IVA), 2026-11-06](https://www.laskakit.cz/ms-wh-sp-rg-srazkomer/) |
| Detritos | Cable de ruptura (alambre y conector) | 3.000 | — | referencia |
| Vibración | Geófono SM-24 10 Hz | 93.488 | 10 años | [cotizado: USD 69.95 en SparkFun (SEN-11744), 2026-11-06](https://www.sparkfun.com/geophone-sm-24-with-insulating-disc.html) |
| Conversor | ADS1115 16 bits (geófono y humedad) | 4.000 | 8 años | referencia |
| Humedad | SEN0193 capacitivo, bordes sellados con epoxi | 10.879 | 2 años | [cotizado: USD 8.14 en ichome (DFRobot SEN0193), 2026-11-06](https://ichome.com/product-detail/dfrobot/sen0193) |
| Energía en reposo | powerTimer: PCB (Gerber de jfm92) + RV-3028-C7 + AO3401A, ~USD 12 c/u | 16.038 | 8 años | referencia |
| Batería | LiFePO4 32650 3,2 V 6 Ah y portapila | 12.000 | 5 años | referencia |
| Carga solar | Controlador MPPT CN3791 con protección térmica | 4.500 | 6 años | referencia |
| Panel | Panel solar 6 W | 13.000 | 10 años | referencia |
| Caja | Policarbonato IP67, prensaestopas y ventana plástica para el radar | 15.000 | 10 años | referencia |
| Montaje | Mástil liviano, brazo al cauce, abrazaderas | 12.000 | 10 años | referencia |
| Varios | Cables, conectores y tornillería | 6.000 | 5 años | referencia |
| | **Total** | **344.790** | | |

**Repetidor**

| Función | Componente | CLP | Vida útil | Precio |
|---|---|---:|---:|---|
| Placa | LilyGO T-Beam Supreme 915 MHz | 80.150 | 6 años | [cotizado: USD 59.97 en Rokland (EE. UU.), 2026-11-06](https://store.rokland.com/products/lilygo-t-beam-supreme-esp32-s3-lora-development-board-sx1262-915mhz-gps-l76k-or-u-blox) |
| Antena | Omnidireccional 915 MHz 6 dBi (fibra de vidrio) | 14.000 | 8 años | referencia |
| Batería | LiFePO4 2 × 32650 (12 Ah) y portapila | 24.000 | 5 años | referencia |
| Carga solar | Controlador MPPT CN3791 | 4.500 | 6 años | referencia |
| Panel | Panel solar 10 W | 18.000 | 10 años | referencia |
| Caja | Policarbonato IP67 | 10.000 | 10 años | referencia |
| Montaje | Mástil y abrazaderas | 8.000 | 10 años | referencia |
| Varios | Cables y conectores | 4.000 | 5 años | referencia |
| | **Total** | **162.650** | | |

**Gateway del piloto (fase 1)**

| Función | Componente | CLP | Vida útil | Precio |
|---|---|---:|---:|---|
| RNode | LilyGO T-Beam Supreme con firmware RNode | 80.150 | 6 años | [cotizado: USD 59.97 en Rokland (EE. UU.), 2026-11-06](https://store.rokland.com/products/lilygo-t-beam-supreme-esp32-s3-lora-development-board-sx1262-915mhz-gps-l76k-or-u-blox) |
| Antena | 915 MHz 5,8 dBi con cable de 3 m, en el techo de INACAP | 15.000 | 8 años | referencia |
| Cable | USB-C de 2 m | 3.000 | 5 años | referencia |
| Equipo | Notebook de INACAP (existente): gateway y central del piloto | 0 | 5 años | existente |
| | **Total** | **98.150** | | |

**Gateway de terreno (mini-PC)**

| Función | Componente | CLP | Vida útil | Precio |
|---|---|---:|---:|---|
| Equipo | Raspberry Pi 5 de 2 GB (≈ 5–12 W) | 103.579 | 5 años | [cotizado: USD 77.50 en Raspberry Pi, precio oficial desde 2026-10-01, 2026-11-06](https://www.phoronix.com/news/Raspberry-Pi-5-2GB-Price-77.50) |
| Fuente | Fuente oficial 27 W y disipador | 18.000 | 5 años | referencia |
| Disco | SSD USB 128 GB (una microSD no aguanta escritura continua) | 28.000 | 5 años | referencia |
| RNode | LilyGO T-Beam Supreme con firmware RNode | 80.150 | 6 años | [cotizado: USD 59.97 en Rokland (EE. UU.), 2026-11-06](https://store.rokland.com/products/lilygo-t-beam-supreme-esp32-s3-lora-development-board-sx1262-915mhz-gps-l76k-or-u-blox) |
| Antena | 915 MHz 5,8 dBi con cable de 3 m | 15.000 | 8 años | referencia |
| Enlace alternativo | Módem 4G USB (Huawei E3372 o equivalente) | 35.000 | 4 años | referencia |
| Respaldo | LiFePO4 12,8 V 20 Ah, cargador y conversor 12→5 V | 110.000 | 8 años | referencia |
| Caja | Gabinete IP65, cables y conectores | 25.000 | 10 años | referencia |
| | **Total** | **414.729** | | |

### Resultado

| Equipo | Costo | Tope | ¿Cumple? |
|---|---:|---:|---|
| Conjunto (2 sensores + 1 repetidor) | 852.230 | 500.000 | ❌ excede en 70 % |
| Gateway del piloto | 98.150 | 400.000 | ✅ |
| Gateway de terreno | 414.729 | 400.000 | ❌ excede en 4 % |

**Qué encarece el conjunto:** el geófono SM-24 (93.488 por nodo) y la placa T-Beam Supreme (80.150 por equipo). Entre
los dos suman el 50 % del conjunto. Respecto de la lista anterior (dólar a 950), la cotización subió el conjunto en
~85.000: T-Beam USD 52 → 59,97, radar USD 15 → 18,66 y JSN-SR04T importado. El gateway de terreno pasa su tope en un
4 % porque la Raspberry Pi 5 de 2 GB subió de USD 55 a 77,50 (alza de memoria, octubre de 2026); un mini-PC usado o la
Pi 5 de 1 GB lo dejan bajo el tope.

**Decisión del equipo (2026-11-06): se sigue la recomendación del especialista** para los nodos (radar con respaldo
JSN-SR04T + DS18B20, geófono SM-24, T-Beam Supreme) aunque el conjunto exceda el tope. La lista de materiales vive en
`central/costos.py` (con la vida útil de cada pieza) y la app la muestra en «Costos y gasto», con el gasto a 1, 5 y 10
años por fase (docs/COSTOS.md).

**Alternativas evaluadas y descartadas** (quedan como referencia si el financiamiento lo exige):

| Cambio | Ahorro en el conjunto | Conjunto | Costo técnico |
|---|---:|---:|---|
| Geófono de exploración 10 Hz tipo GS-20DX (USD 18) en vez del SM-24 | 133.380 | 633.386 | misma banda y sensibilidad parecida; se fabrica en grandes series para prospección |
| + Heltec WiFi LoRa 32 V3 (USD 20) en vez del T-Beam Supreme, en los 3 equipos | 123.120 | 510.266 | sin GPS ni PMU AXP2101 (la hora la da el RTC de la powerTimer); hay que portar los pines del firmware |
| + sin el respaldo JSN-SR04T + DS18B20 | 21.000 | 489.266 ✅ | contradice el diagnóstico (p. 6), que pide respaldo para el radar |
| Caja de policarbonato más simple, montaje compartido | ~10.000–20.000 | — | menos margen de hermeticidad |

Con el GS-20DX y la Heltec V3 el conjunto queda a ~$10.000 del tope, y una cotización real puede bajarlo o subirlo.
La electrónica es solo una parte del costo en terreno: la obra física (poste, anclaje, protección contra crecidas) y la
instalación no están en esta lista.
