# Trama de telemetría (24 B): diccionario completo

La trama es el mensaje que cada nodo sensor (y cada repetidor, como latido) envía al gateway. Es la trama binaria
del informe técnico (§3.1) con dos ajustes que pide el diagnóstico (contador anti-repetición y autenticación por
nodo). Viaja como **datos de un paquete Reticulum** (ver [RETICULUM.md](RETICULUM.md)) y nunca como JSON en el aire.

- Especificación de referencia: `comun/telemetria.py` (Python, gateway).
- Implementación del nodo: `firmware/lib/telemetria/Telemetria.cpp/.h` (C++, ESP32-S3 y PC).
- Las dos deben coincidir **byte a byte**. Lo comprueban `pruebas/test_telemetria.py` y
  `firmware/pruebas/prueba_telemetria.cpp` con el vector del ejemplo de la sección 6.

## 1. De la trama del informe a la de 24 B

| Informe (§3.1, 20 B) | Trama del prototipo (24 B) | Por qué |
|---|---|---|
| `Node_ID (2B)` | `node_id (2B)` | igual |
| — | `seq (4B)` | el diagnóstico exige un **contador monotónico persistente** dentro de la trama para bloquear la repetición de tramas viejas (Ley 21.663, control anti-replay) |
| `Timestamp (4B)` | `timestamp (4B)` | igual (segundos UNIX del RTC RV-3028-C7) |
| `Batería (2B)` | `bateria (2B)` | igual, en mV |
| `Distancia_cm (2B)` | `distancia (2B)` | igual, en cm. Ahora la mide el radar HLK-LD2413 (o el JSN-SR04T de respaldo, ver flags) |
| `Lluvia_mm (2B)` | `lluvia (2B)` | en décimas de mm (resolución del pluviómetro: 0,2 mm por pulso) |
| `Humedad (2B)` | `humedad (2B)` | en décimas de % (SEN0193 por el ADS1115) |
| `Flags/Status (2B)` | `flags (2B)` | 13 banderas definidas (sección 3), incluido el geófono |
| `CRC (4B)` | `mac (4B)` | un CRC solo detecta errores, y LoRa y Reticulum ya traen el suyo. El MAC (HMAC-SHA256 truncado con la clave propia del nodo) detecta errores **y** falsificaciones |

El informe pedía cifrar con AES-128 CCM (RadioLib). No hace falta: **Reticulum ya cifra cada paquete** hacia el
gateway (intercambio X25519 efímero + AES-CBC + HMAC-SHA256, sección 7). La trama va cifrada de punta a punta y el
MAC por nodo agrega lo que Reticulum no da en un paquete a un destino SINGLE: saber **qué nodo** lo envió.

**Tamaño en el aire.** 24 B de datos caben en un solo bloque AES de 32 B, igual que 20 B o 31 B. El paquete Reticulum
completo mide 131 B, así que el tiempo en el aire es el mismo con cualquiera de esas tramas. Lo que más pesa es la
sobrecarga de Reticulum (cabecera + clave efímera + IV + HMAC), no los datos.

## 2. Campos (big-endian, sin relleno)

| Offset | Largo | Campo | Tipo | Unidad / codificación | Rango útil | Sin dato | Lo produce |
|---:|---:|---|---|---|---|---|---|
| 0 | 2 | `node_id` | uint16 | identificador del nodo (`config.NODOS`) | 1–65535 | — | configuración (build flag `NODE_ID`) |
| 2 | 4 | `seq` | uint32 | contador de tramas del nodo, +1 por trama | 0–4 294 967 295 (da la vuelta) | — | `NodoApp`, persistido (ver 4) |
| 6 | 4 | `timestamp` | uint32 | segundos UNIX UTC al medir | 2026–2106 | `FLAG_SIN_HORA` | RTC RV-3028-C7 (`setUNIX`/`getUNIX`) |
| 10 | 2 | `bateria` | uint16 | mV de la batería | 2500–4400 | — | divisor resistivo al ADC / PMU del T-Beam |
| 12 | 2 | `distancia` | uint16 | cm desde la cara del sensor hasta el agua | 20–1000 | `0xFFFF` + `FLAG_FALLA_NIVEL` | radar HLK-LD2413; respaldo JSN-SR04T (`FLAG_NIVEL_RESPALDO`) |
| 14 | 2 | `lluvia` | uint16 | décimas de mm desde la trama anterior | 0–6553,4 mm | — (`0xFFFE` = saturada, `FLAG_LLUVIA_SATURADA`) | pulsos del balancín × 0,2 mm |
| 16 | 2 | `humedad` | uint16 | décimas de % de humedad volumétrica | 0–100,0 % | `0xFFFF` | SEN0193 por el ADS1115, calibrada por sitio |
| 18 | 2 | `flags` | uint16 | banderas (sección 3) | — | — | `NodoApp` |
| 20 | 4 | `mac` | 4 bytes | `HMAC-SHA256(K_nodo, bytes 0..19)[:4]` | — | — | `codificar()` |

Reglas de codificación (iguales en C++ y Python):
- Los decimales se redondean al entero más cercano (`v × escala + 0,5`). Lo negativo queda en 0 y lo que excede el
  tope se recorta (lluvia → `0xFFFE`, humedad → 1000).
- `seq` se toma módulo 2³².
- El nivel no viaja: el gateway lo calcula como `altura_sensor_cm − distancia` (la altura de montaje está en
  `config.NODOS`). Así el nodo no necesita saber dónde está montado y el gateway puede corregirlo sin reprogramarlo.
- La temperatura del DS18B20 **no viaja**: el nodo la usa para compensar la velocidad del sonido del JSN-SR04T
  (v = 331,3 + 0,606·T m/s) antes de calcular la distancia.

## 3. Banderas (`flags`, bit 0 = menos significativo)

| Bit | Máscara | Nombre (C++ / texto en Bronze) | Significado | Quién la pone | Qué hace el gateway |
|---:|---|---|---|---|---|
| 0 | `0x0001` | `FLAG_BATERIA_BAJA` / `bateria_baja` | batería bajo `bateria_baja_mv` | nodo | aviso técnico en el panel |
| 1 | `0x0002` | `FLAG_FALLA_NIVEL` / `falla_sensor` | ni el radar ni el JSN-SR04T dieron distancia | nodo | lectura de nivel inválida; el semáforo pasa a GRIS si no hay otra señal |
| 2 | `0x0004` | `FLAG_TRIP_WIRE` / `trip_wire` | cable de ruptura cortado | nodo (despierta por `EXT_INT`) | **ROJO** durante 2 h desde el primer corte (`TRIP_ACTIVO_S`); después, aviso de mantención |
| 3 | `0x0008` | `FLAG_MODO_RAPIDO` / `modo_rapido` | transmisión adaptativa activa | nodo | informativo (más lecturas por minuto) |
| 4 | `0x0010` | `FLAG_LLUVIA_SATURADA` / `lluvia_saturada` | la lluvia del intervalo no cabe en 16 bits | nodo | se marca la lectura |
| 5 | `0x0020` | `FLAG_SIN_HORA` / `sin_hora` | RTC sin sincronizar | nodo | usa la hora de llegada como `timestamp` |
| 6 | `0x0040` | `FLAG_VIB_AMARILLO` / `vib_amarillo` | geófono ≥ 40 µm/s RMS | nodo (`vib_amarillo_um_s`) | `vib_nivel = 1`: AMARILLO y respaldo de un salto de nivel en el Kalman |
| 7 | `0x0080` | `FLAG_VIB_ROJO` / `vib_rojo` | geófono ≥ 250 µm/s RMS | nodo (`vib_rojo_um_s`) | `vib_nivel = 2`: AMARILLO («confirmar con el nivel») y respaldo. **Nunca da rojo por sí sola** (sismo, tránsito) |
| 8 | `0x0100` | `FLAG_NIVEL_RESPALDO` / `nivel_respaldo` | radar sin eco: la distancia es del JSN-SR04T compensado | nodo | se acepta la lectura y se marca (más ruido esperado) |
| 9 | `0x0200` | `FLAG_SIN_TEMP` / `sin_temp` | DS18B20 sin lectura: JSN compensado con 20 °C | nodo | aviso técnico (posible deriva de varios cm) |
| 10 | `0x0400` | `FLAG_REINICIO` / `reinicio` | primera trama tras un arranque en frío | nodo | acepta el salto hacia adelante del `seq` |
| 11 | `0x0800` | `FLAG_DESPERTAR_EXT` / `despertar_ext` | despertó fuera de su ciclo (`EXT_INT` de la powerTimer: cable o botón) | nodo | informativo |
| 12 | `0x1000` | `FLAG_REPETIDOR` / `repetidor` | latido de un repetidor: los campos de sensores no aplican | repetidor | solo estado técnico (batería, RSSI, saltos) |
| 13 | `0x2000` | `FLAG_HORA_VIEJA` / `hora_vieja` | la hora del RTC no se confirma con el GPS hace más de 48 h (`hora_vieja_s`): puede haber derivado | nodo (`edad_hora_s()`) | acepta la trama y la marca; la app avisa al técnico (revisar antena o cielo del GPS) |
| 14–15 | `0xC000` | reservados | deben ir en 0 | — | **rechaza la trama** (firmware de otra versión) |

Los umbrales del geófono están en dos lugares que deben coincidir: `config.VIBRACION` (gateway) y
`firmware/src/ConfigNodo.h` (`vib_amarillo_um_s`, `vib_rojo_um_s`).

## 4. Claves, MAC y contador

**Clave del nodo.** `K_nodo = HMAC-SHA256(K_maestra, "edgeiot-nodo" ‖ node_id (2 B, big-endian))[:16]`.
- La clave maestra (16 B) vive **solo en el gateway** (`EDGE_CLAVE_MAESTRA`).
- Cada nodo recibe únicamente su clave derivada (`python -m gateway.aprovisionar` imprime las build flags). Si roban
  un nodo y le extraen la clave, no se compromete a los demás: basta con reaprovisionar ese `node_id`.
- La clave de prueba del repositorio (`000102…0f`) solo sirve para la simulación. El gateway en modo `terreno` se
  niega a arrancar con ella.

**MAC.** `mac = HMAC-SHA256(K_nodo, bytes 0..19)[:4]`. El gateway lo recalcula y compara en tiempo constante.
- 4 B dan 2³² posibilidades: un atacante sin la clave acierta una vez cada ~4.300 millones de intentos. Con
  ~1,35 s por paquete en SF10, le tomaría en promedio unos 90 años de transmisión continua, y lo detectaría la
  cuarentena mucho antes. Es el mismo criterio de los MAC truncados de LoRaWAN (MIC de 4 B).
- Cualquier byte alterado invalida la trama (`test_rechaza_cualquier_byte_alterado`).

**Contador `seq`.** Sube en 1 por trama y viaja en claro dentro del cuerpo autenticado.
- El gateway descarta una trama cuyo `(node_id, seq)` ya vio (copias de la malla) y deduplica también por
  `(node_id, timestamp)` en Silver (clave compuesta del diagnóstico).
- **Persistencia entre reinicios**: con la powerTimer el MCU se apaga del todo en cada ciclo.
  - El estado del nodo (con el `seq`) se guarda en NVS al final de cada ciclo.
  - Además se guarda una **reserva**: un valor que todavía no se usó, que avanza de a 16 tramas
    (`NodoApp::nuevo_seq`, `ConfigNodo::reserva_seq`).
  - Si se pierde el estado (corte a mitad de un ciclo, flash borrada), el nodo sigue desde la reserva y marca
    `FLAG_REINICIO`: nunca repite un valor ya usado.
  - La reserva escribe la flash una vez cada 16 tramas.
- Verificación monotónica en el gateway (Etapa 4): se rechaza un `seq` menor o igual al último aceptado, salvo un
  salto hacia adelante con `FLAG_REINICIO`.

## 5. Cómo se arma y cómo se lee

En el nodo (`NodoApp::ciclo_sensor`, en el mismo orden):
1. `seq = estado.seq++`; `timestamp = RTC`. Si es la primera trama tras un arranque, `FLAG_REINICIO`.
2. Nivel: radar. Si no hay eco, JSN-SR04T compensado por el DS18B20 (`FLAG_NIVEL_RESPALDO`; sin DS18B20,
   `FLAG_SIN_TEMP`). Si ninguno responde, `0xFFFF` + `FLAG_FALLA_NIVEL`.
3. Lluvia (pulsos acumulados × 0,2 mm), humedad, batería y cable de ruptura.
4. Geófono: velocidad RMS frente a los umbrales → `FLAG_VIB_*`. Sobre el amarillo, modo rápido.
5. Modo rápido si la mediana del nivel cambió más de 4 cm o hubo vibración → `FLAG_MODO_RAPIDO`.
6. `codificar()` → 24 B → cola de pendientes → `RNS::Packet(destino_gateway, trama).send()`.

En el gateway (`gateway/rns_gateway.py` → `gateway/ingesta.py`):
1. Reticulum descifra el paquete y entrega los 24 B a `Gateway.al_recibir`, con RSSI, SNR y saltos.
2. `T.node_id_de()` lee el `node_id` (y valida el largo). Si el nodo no está registrado → cuarentena.
3. `T.decodificar()` verifica el MAC y los bits reservados. Si falla → cuarentena con el motivo.
4. `seq` repetido → descartado como duplicado.
5. El registro (`Lectura.a_dict()` + metadatos de red) pasa a la capa crítica (Kalman + semáforo, < 1 ms) y a Bronze.

```python
from comun import telemetria as T
clave = T.derivar_clave_nodo(bytes.fromhex(maestra_hex), 1)
trama = T.codificar(T.Lectura(1, 42, 1789732800, 4012, 224, 1.4, 31.5, T.FLAG_MODO_RAPIDO), clave)   # 24 B
lect = T.decodificar(trama, clave)          # MensajeInvalido si el MAC, el largo o los flags no calzan
lect.a_dict()   # {'node_id': 1, 'seq': 42, …, 'vib_nivel': 0, 'flags_txt': 'modo_rapido'}
```

Columnas que deja en Bronze cada trama aceptada: `node_id, seq, timestamp, bateria_mv, distancia_cm, lluvia_mm,
humedad_pct, flags, vib_nivel, flags_txt` + `rx_epoch, rssi_dbm, snr_db, saltos, bytes_aire, payload_hex,
latencia_s, via_node, proc_ms`. Las rechazadas van a `datos/cuarentena/` con `payload_hex` y `motivo`.

## 6. Ejemplo resuelto (vector de prueba)

Nodo 1, clave maestra de prueba `000102030405060708090a0b0c0d0e0f` → `K_nodo = e03a0dd3c545cb3d015c41b02a99dd36`.
Lectura: `seq` 42, 2026-09-18 12:00:00 UTC, 4,012 V, 224 cm, 1,4 mm, 31,5 %, modo rápido + vibración amarilla.

```
00 01 | 00 00 00 2a | 6a ad 27 c0 | 0f ac | 00 e0 | 00 0e | 01 3b | 00 48 | 0a 1a 7a 4d
node  | seq = 42    | 1789732800  | 4012  | 224   | 14    | 315   | 0x48  | MAC
```

`0x0048` = bit 3 (modo rápido) + bit 6 (vibración amarilla). El firmware (`prueba_telemetria`) y Python producen
exactamente `00010000002a6aad27c00fac00e0000e013b00480a1a7a4d`.

## 7. Cómo viaja dentro de Reticulum

La trama es el contenido (`data`) de un paquete Reticulum de tipo DATA dirigido al destino SINGLE
`edgeiot.telemetria` del gateway:

| Parte | Bytes | Contenido |
|---|---:|---|
| Cabecera | 19 | flags del paquete + saltos (2), hash del destino (16), contexto (1) |
| `transport_id` | +16 | solo si el paquete pasa por un nodo de transporte (el repetidor N02) |
| Clave pública efímera X25519 | 32 | una por paquete: cada trama se cifra con una clave nueva (secreto hacia adelante) |
| IV | 16 | vector de inicialización de AES-CBC |
| Texto cifrado | 32 | los 24 B de la trama + relleno PKCS#7 hasta un bloque de 32 B |
| HMAC-SHA256 | 32 | autentica el token cifrado (encrypt-then-MAC) |
| **Total** | **131** (147 por el repetidor) | + 1 B de encabezado RNode en el aire |

- Con RNS 1.5.7 (gateway) el token usa **AES-256-CBC + HMAC-SHA256** (clave derivada de 64 B); con 32 B usa
  AES-128-CBC (modo heredado). La versión fijada de microReticulum en el nodo define cuál usa: se verifica en banco.
- Tiempo en el aire a 915 MHz, 125 kHz, CR 4/5: **1,35 s en SF10** (1,48 s por el repetidor), 0,74 s en SF9 y
  2,95 s en SF11 (`simulador.red.tiempo_aire_s`).
- `PROVE_APP`: el gateway devuelve la prueba de entrega **solo** de las tramas críticas (`T.es_critica`: cable cortado
  o geófono rojo), y también de sus reintentos duplicados, porque la prueba anterior pudo perderse. El nodo las
  envía con `receipt_send()` y las reintenta hasta 3 veces con espera aleatoria (`NodoApp::enviar_con_prueba`). Las
  demás tramas van sin prueba, para no ocupar el aire.
- Antes de transmitir, el nodo espera entre 0 y 2 s al azar: los dos sensores despiertan con el mismo período y sin
  esa espera chocarían en el aire.

Para enviar la trama desde otro programa (por ejemplo, un banco de pruebas en Python con un RNode por USB):

```python
import RNS
from comun import telemetria as T
RNS.Reticulum()                                            # usa ~/.reticulum/config (con su RNodeInterface)
hash_gw = bytes.fromhex(open("datos/hash_gateway.txt").read())
RNS.Transport.request_path(hash_gw)                        # espera el anuncio o la ruta (has_path)
id_gw = RNS.Identity.recall(hash_gw)
destino = RNS.Destination(id_gw, RNS.Destination.OUT, RNS.Destination.SINGLE, "edgeiot", "telemetria")
RNS.Packet(destino, T.codificar(lectura, clave_nodo)).send()
```

En C++ (microReticulum) es lo mismo que hace `NodoApp::enviar_pendientes`:
`RNS::Packet(_dest_gateway, RNS::Bytes(trama, LARGO_MENSAJE)).send()`.

## 8. Compatibilidad y versiones

- La trama **no lleva byte de versión** (el informe no lo tiene). El gateway reconoce el formato por el largo
  (24 B) y rechaza los bits reservados en uso.
- Una versión futura debe cambiar el largo o usar un bit reservado, y actualizar a la vez `Telemetria.cpp`,
  `telemetria.py`, el vector de la sección 6 y las dos pruebas.
- Las tramas de 31 B (v3, versión anterior en `edge_iot_prototipo/`) se rechazan por largo.
