# Nodo V2 (ViQu): placa propia, GPS para la hora, consumo ajustado y caja impresa

Etapa 18 del Plan 2027. Especificación para que el integrante de telecomunicaciones (T4) dibuje la placa en KiCad.

- **Prototipos del banco (TRL 4):** siguen con el T-Beam Supreme, porque ya existe el firmware.
- **TRL 5 y 6:** ya con la placa propia.
- **Firmware:** es el mismo. Solo cambia la capa de hardware (`HalEsp32`), con un `BOARD_VIQU_V2` nuevo de pines.

## 1. Por qué una placa propia y no el T-Beam

| | T-Beam Supreme (genérica) | Placa ViQu V2 (propia) |
|---|---|---|
| Qué trae | ESP32-S3, SX1262, GPS, PMU AXP2101, pantalla, botones, cargador USB | Solo lo que usa el nodo |
| Reposo profundo | ~0,6 mA (modelo de `simulacion/lote.py`): la PMU y los periféricos siguen tomando corriente | ~20 µA estimados (§3) |
| Costo de la placa | $80.150 por equipo (cotizado 2026-11-06) | A cotizar: el BOM sin pantalla, PMU ni USB debería bajar |
| Control | Pines y PMU fijados por el fabricante | Interruptores de carga por sensor, GPS solo cuando hace falta |
| Mercado | Placa de desarrollo: un cliente la ve como prototipo | Producto propio, con su número de serie y su diseño |

## 2. Bloques de la placa

```
                  LiFePO4 32650 (6 Ah) ─┬─ MPPT CN3791 ── panel 6 W
                                        │
                     buck-boost de baja Iq (p. ej. TPS63802) ── 3,3 V
                                        │
     ┌──────────────────────────────────┼─────────────────────────────────────┐
     │ ESP32-S3 (módulo, p. ej. ESP32-S3-MINI-1)                              │
     │   ├─ SX1262 (módulo 915 MHz, p. ej. E22-900M22S) ── antena 3 dBi        │
     │   ├─ RV-3028-C7 (RTC de cristal, ~45 nA) ── siempre alimentado          │
     │   ├─ interruptor de carga ── GNSS (p. ej. L76K o MAX-M10S) + supercondensador en V_BCKP
     │   ├─ interruptor de carga ── radar HLK-LD2413 (UART)                   │
     │   ├─ interruptor de carga ── ADS1115 + SM-24 + SEN0193 (I²C)           │
     │   ├─ interruptor de carga ── JSN-SR04T + DS18B20 (respaldo)            │
     │   ├─ pluviómetro (balancín, interrupción, despierta en reposo)         │
     │   └─ cable de ruptura (pull-up 10 MΩ, despierta en reposo)             │
     └────────────────────────────────────────────────────────────────────────┘
```

- **Componentes:** los números de parte son candidatos con disponibilidad a confirmar; T4 decide.
- **Interruptores de carga:** cada sensor se alimenta solo mientras mide. En reposo, la placa queda con el ESP32 en
  sueño profundo, el SX1262 dormido, el RTC y el regulador.
- **GNSS:** con su propio interruptor. El supercondensador en V_BCKP mantiene las efemérides, así que la
  sincronización diaria es un arranque en caliente de pocos segundos y no uno en frío de casi un minuto.
- **Conectores por sensor:** con llave mecánica, para que el mismo PCB sirva a las dos variantes (§5).

## 2A. Memoria integrada en la placa (sin módulo SD)

Decisión del equipo (2026-11-12): **la memoria va soldada en la placa**, no en un módulo de tarjeta microSD.

**Por qué no una SD en terreno:**
- los contactos del zócalo se oxidan con la humedad y la sal, y se sueltan con la vibración de una crecida;
- la tarjeta es un consumible de calidad variable (falsificaciones) y se la pueden llevar;
- cada escritura toma decenas de mA, y la tarjeta no tolera bien los cortes de energía a mitad de escritura.

**Cuánto hay que guardar en un nodo sensor:**
- una trama de 24 B cada 5 min son ≈ 7 kB al día, ≈ 2,5 MB al año;
- en modo rápido (1 min) durante un evento son ≈ 35 kB al día;
- se guarda para reenviar si el enlace se cae (*store-and-forward*) y como «caja negra» del equipo.

**Opciones, de más simple a más capaz:**

| Opción | Capacidad | Para qué alcanza | Nota |
|---|---|---|---|
| Flash interna del módulo ESP32-S3 (variantes N8 o N16: 8 o 16 MB) | ≈ 4–12 MB libres después del firmware y la OTA | 1,5 a 4 años de tramas | Sin pieza adicional: una partición LittleFS (con nivelación de desgaste) |
| SPI NOR soldada (p. ej. W25Q128JV, 16 MB) | 16 MB | > 5 años, y separada del firmware | Sobrevive a un borrado o una actualización del firmware |
| SPI NAND (p. ej. W25N01GV, 128 MB) o eMMC | 128 MB o más | Gateway propio, registros largos | Para el gateway: cola de días sin 4G ni satélite |

**Recomendación:**
- **Nodo:** módulo con 16 MB de flash, más una SPI NOR de 16 MB como caja negra independiente del firmware. Ambas
  memorias están en el BOM a cotizar.
- **Gateway propio, si se diseña:** SPI NAND o eMMC.
- **Firmware pendiente:** el reenvío de las tramas guardadas cuando vuelve el enlace (cola en LittleFS con el `seq`).
  El gateway ya descarta los duplicados por (MAC, seq).

## 2B. ¿ESP32-S3 u otro procesador?

| Chip | Reposo profundo (orden) | A favor | En contra |
|---|---|---|---|
| **ESP32-S3** (actual) | decenas de µA en una placa bien hecha | El firmware y microReticulum ya corren; Wi-Fi para configurar en terreno | Más consumo despierto y en reposo que un nRF |
| nRF52840 (p. ej. módulo RAK4630, que ya trae el SX1262) | pocos µA | El RNode firmware y Meshtastic lo usan; BLE | Hay que portar `HalEsp32` y verificar microReticulum |
| STM32WL (MCU y LoRa en un solo chip) | ~1 µA o menos | Un solo chip: menos BOM | Sin port de Reticulum conocido: sería escribirlo |
| ESP32-C6 | µA bajos | RISC-V, Wi-Fi 6 y 802.15.4 | Ventaja menor frente al S3 para este uso |

**Decisión para la tesis (TRL 6):**
- **Se mantiene el ESP32-S3**, porque el firmware existe y el consumo lo domina el tiempo despierto (§3), no el
  reposo.
- **Para V3:** evaluar el nRF52840 (RAK4630) midiendo en banco el mismo ciclo. Si el reposo baja de verdad y
  microReticulum corre, se cambia.

## 3. ¿Hace falta la placa experimental de reposo (powerTimer)?

**Con la placa propia, no.** La powerTimer corta la alimentación entre mediciones (~50 nA). Ese corte solo vale la pena
si el reposo de la placa es alto, como en el T-Beam. El consumo diario lo domina el tiempo despierto, no el reposo.

Supuestos del modelo de energía (`simulacion/lote.py`, `HalSim.cpp`):
- cada ciclo dura ~5 s despierto a ~90 mA (arranque, radar ~3 s, Reticulum);
- hay un ciclo cada 300 s en seco;
- el GPS sincroniza una vez al día, ~30 s a ~25 mA.

| Placa | Reposo | Promedio | mAh/día | Días con 6 Ah sin sol |
|---|---|---|---|---|
| T-Beam sin powerTimer | 0,6 mA | ≈ 2,10 mA | ≈ 50 | ≈ 120 |
| T-Beam con powerTimer | 50 nA | ≈ 1,50 mA | ≈ 36 | ≈ 165 |
| **ViQu V2 sin powerTimer** | **≈ 20 µA** | **≈ 1,52 mA** | **≈ 37** | **≈ 160** |

**Cómo leer la tabla:**
- La powerTimer compensaba la fuga del T-Beam. Con la placa propia, la diferencia queda en ~1 %.
- **Se conserva el RV-3028-C7** soldado en la placa. Da la hora con cristal entre sincronizaciones, cosa que el reloj
  interno del ESP32 no hace bien en sueño profundo, y despierta al nodo con su alarma.
- **La palanca grande es el tiempo despierto.** Bajar los 5 s a 2,5 s reduce el consumo casi a la mitad. Se logra
  alimentando el radar solo durante la medición y acortando su estabilización.
- **Hay que medirlo:** estas cifras salen del modelo y se confirman con un amperímetro en banco (TRL 4).
- **La powerTimer tampoco tiene licencia** (`docs/HARDWARE.md` §2): sacarla también simplifica la propiedad
  intelectual.

## 4. Hora: GPS y calidad de la hora

**Por qué importa:**
- La alerta compara la cabecera con la salida: la crecida tarda ~23 min en recorrer 7 km.
- El Kalman y el modelo usan series a 5 min.
- Si los relojes de dos nodos se separan, la muestra queda **distorsionada**: una subida en la salida puede parecer
  anterior a la de la cabecera.

**Cambios ya en el firmware (válidos también para el T-Beam):**
- `HalEsp32::sincronizar_hora_gps`:
  - enciende el GNSS (ALDO4 de la AXP2101 en el Supreme, a confirmar en banco) solo durante el intento. Antes no se
    encendía y el GPS nunca daba la hora;
  - sincroniza en el primer arranque y cada 24 h;
  - si un intento falla, no reintenta hasta 6 h después. Antes, un nodo sin cielo quedaba 90 s despierto en **cada**
    ciclo.
- **Bandera nueva `FLAG_HORA_VIEJA` (bit 13):**
  - la hora del RTC no se confirma con el GPS hace más de 48 h (`hora_vieja_s`);
  - el gateway acepta la trama y la marca, y la app avisa al técnico.
  - Los bits 14–15 siguen reservados.
  - Las tramas sin el bit decodifican igual que antes (`docs/TRAMA.md` §3).

## 5. Dos variantes del mismo PCB (acordes al mercado)

| Variante | Sensores | Para quién | Por qué |
|---|---|---|---|
| **ViQu Nivel** | Radar, batería, GPS (sin geófono, cable ni pluviómetro) | Juntas de vigilancia, canalistas, mineras: medición de extracciones (MEE) | Ingreso recurrente todo el año; más barata |
| **ViQu Quebrada** | Completa: radar + JSN-SR04T de respaldo, pluviómetro, cable de ruptura, geófono SM-24, humedad SEN0193 | Municipios, sanitarias, MOP | La alerta temprana, el diferenciador |

## 6. Caja y piezas impresas

**Decisión del equipo:** piezas impresas en **PLA con pintura resistente a UV**, por la experiencia de CEAZA con
elementos así en alta cordillera (comunicación del equipo; no se cita como fuente pública).

**Riesgo a declarar:**
- El PLA se ablanda cerca de los 55–60 °C.
- En los valles bajos de Coquimbo, una caja al sol puede pasar esa temperatura por dentro.
- El diagnóstico de JP desaconsejaba PLA y PETG a la intemperie (`docs/HARDWARE.md` §1).

**Cómo se usa sin arriesgar la electrónica:**
- PLA blanco o claro con pintura UV en las piezas expuestas: soportes, escudo de radiación del pluviómetro y del
  sensor de temperatura, visera del radar, carcasa exterior.
- La electrónica va en un recinto sellado, con junta y recubrimiento conformado en la placa.
- Doble pared con cámara de aire o visera para sombra.
- **Se valida en los sectores de resistencia (TRL 5):** un registrador de temperatura y humedad dentro de cada caja,
  en costa, valle y altura.
- **Plan B:** si en el valle se pasan los 50 °C, la carcasa exterior se imprime en ASA o PETG, o se usa una caja
  comercial de policarbonato, y el PLA queda solo en altura y en piezas no estructurales.

## 7. Qué tiene que hacer T4

1. Esquemático en KiCad con los bloques del §2: medir corrientes de fuga de cada interruptor y del regulador en la
   hoja de datos.
2. PCB de 2 capas con plano de tierra bajo el SX1262 y su antena; conectores con llave.
3. 5 placas de prueba (fabricación y montaje en servicio externo, a cotizar).
4. `BOARD_VIQU_V2` en `firmware/platformio.ini` y en `HalEsp32.h`: pines, interruptores de carga y GNSS.
5. Banco: consumo en reposo y por ciclo con amperímetro; tiempo de sincronización GPS en caliente; deriva del RTC
   en 7 días.
6. Caja: diseño en CAD de las piezas impresas, con la visera del radar y el escudo de radiación.
7. Memoria a bordo (§2A): la SPI NOR en el esquemático y la partición LittleFS. Junto con el equipo de software, la
   cola de reenvío de tramas.
8. Sensorización: elegir y probar los sensores de cada variante (radar, geófono, pluviómetro, humedad de suelo).
   Cada uno con su interruptor de carga, su protección de entrada (TVS) y su conector con llave. El plan de trabajo
   del integrante de telecomunicaciones está en el documento «ViQu · Sensores, placa propia y datos».
9. Cambios por la revisión de sensores (2026-11-12):
   - **Infrasonido:** se agrega un sensor junto al geófono en la variante Quebrada, como en MAMODIS.
   - **Humedad:** el SEN0193 v1.2 está retirado; se reemplaza por la v2.0 o por un TEROS 10.
   - **Estación de referencia, una por quebrada:** radar profesional (p. ej. VEGAPULS C 21), pluviómetro TB3 con
     sifón y una cámara de bajo consumo que confirma el «peligro sin confirmar».
   - **LD2413:** el fabricante no publica la precisión, así que se mide en la maqueta contra una regla graduada.
