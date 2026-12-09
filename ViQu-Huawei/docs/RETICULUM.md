# Reticulum (RNS) en el prototipo: instalación y configuración por componente

Reticulum Network Stack (Qvist, 2023) es la pila de red de la malla LoRa del prototipo. En esta guía: qué hace en
cada equipo, cómo instalarlo y configurarlo, y qué se adaptó para este caso. La trama que transporta está en
[TRAMA.md](TRAMA.md).

> No es LoRaWAN: Reticulum corre sobre **LoRa punto a punto** (radios RNode o la interfaz propia del firmware), sin
> servidor de red en la nube y con enrutamiento multisalto propio. Por eso funciona en cañones sin línea de vista y
> sin Internet.

## 1. Conceptos mínimos

| Concepto | En el prototipo |
|---|---|
| **Identidad** | Par de claves (X25519 para cifrar + Ed25519 para firmar) de cada equipo. Se guarda en disco o en flash y no cambia. |
| **Destino** | Dirección de una aplicación: `hash(nombre + identidad)`. El gateway escucha en `edgeiot.telemetria` (tipo SINGLE: cifrado hacia esa identidad). Los nodos tienen `edgeiot.nodo.sensor` o `edgeiot.nodo.repetidor`. |
| **Anuncio** | Mensaje firmado que publica un destino y su clave pública. El gateway se anuncia cada 30 min; los nodos, cada 6 h. |
| **Ruta** | Camino aprendido hacia un destino (cuántos saltos y por qué vecino). Los nodos la piden (`request_path`) y la guardan en flash. |
| **Transporte** | Un nodo con transporte activo reenvía paquetes ajenos. **Solo el repetidor N02** (y el gateway si se enlaza con la central). |
| **Interfaz** | Medio físico: `RNodeInterface` (radio LoRa por USB), `TCPClientInterface`/`TCPServerInterface` (Internet), `LoRaVirtualInterface` (simulación). |
| **IFAC** | Clave de red que firma cada paquete de una interfaz. **No se usa**: la malla LoRa no la soporta (sección 7) y la central no usa Reticulum. |

## 2. Topología y parámetros comunes

```
 N01 sensor ──LoRa──┐                                    ┌── HTTPS mTLS 1.3 (cola persistente) ──→ central
                    ├──→ N02 repetidor ──LoRa──→ gateway ┤
 N03 sensor ──LoRa──┘   (transporte)                     └── registro local de alertas (operador COGRID)
```

| Parámetro | Valor | Dónde se define | Por qué |
|---|---|---|---|
| Frecuencia | 915,0 MHz | `config.LORA`, `ParamsRadio` (firmware), `rns_gateway.py` | banda ISM 915–928 MHz (SUBTEL Res. 1.985, literal j.3) |
| Ancho de banda | 125 kHz | ídem | sensibilidad frente a velocidad |
| Factor de dispersión | **SF10** | `config.LORA`, build flag `LORA_SF` | en cañones sin línea de vista SF7–SF8 no alcanzan (Hernández Ortiz et al., 2026; diagnóstico §2) |
| Tasa de código | 4/5 (`codingrate = 5`) | ídem | |
| Potencia | 17 dBm | ídem | con antena ≤ 5 dBi queda bajo 27 dBm de p.i.r.e. (`config.verificar_potencia`, ver NORMATIVA.md) |
| Nombre de la aplicación | `edgeiot` | `ConfigNodo.app`, `rns_gateway.py` | |

Todos los radios de la malla deben tener **los mismos** frecuencia, BW, SF y CR: si uno difiere, no se oyen.

## 3. Gateway (notebook o mini-PC + T-Beam con firmware RNode por USB)

El gateway corre la implementación de referencia de Reticulum en Python. La radio es un T-Beam con el firmware
**RNode** oficial, conectado por USB.

**Instalación**

```bash
pip install -r requirements.txt          # incluye rns>=1.0 y pyserial (probado con rns 1.5.7)
rnodeconf --autoinstall                  # con el T-Beam conectado: detecta la placa y le graba el firmware RNode
rnodeconf /dev/ttyACM0 --info            # comprueba la radio (en Windows: COM5, etc.)
```

**Configuración**: no se edita a mano. `gateway/rns_gateway.py` la genera en `datos/rns_gateway/config` con los
parámetros de `config.LORA`:

```ini
[reticulum]
  enable_transport = No          # el gateway no reenvía tráfico ajeno: es el destino de la malla
  share_instance = Yes
[interfaces]
  [[RNode T-Beam]]
    type = RNodeInterface
    enabled = yes
    port = /dev/ttyACM0
    frequency = 915000000
    bandwidth = 125000
    txpower = 17
    spreadingfactor = 10
    codingrate = 5
```

**Arranque**

```bash
export EDGE_CLAVE_MAESTRA=<32 hex>                       # la clave maestra: SOLO en el gateway
python -m gateway.rns_gateway terreno --solo-hash        # crea la identidad y muestra el hash de edgeiot.telemetria
python -m gateway.aprovisionar                           # build flags de cada nodo (hash del gateway + su clave)
python -m gateway.rns_gateway terreno --puerto /dev/ttyACM0
```

- La identidad queda en `datos/rns_gateway/identidad_gateway`. **Respaldarla**: si se pierde, cambia el hash y hay que
  reaprovisionar todos los nodos.
- Cada trama aceptada va a Bronze, y cada cambio de estado de un sensor al registro de alertas para el operador.
  El estado (contadores, nodos anunciados, interfaces arriba) queda en `datos/estado_gateway.json`.

## 4. Central (servidor en INACAP): sin Reticulum

**Reticulum solo corre en la malla LoRa.** La central no usa Reticulum: recibe los datos por un **único camino**, la
cola persistente del gateway por HTTPS (`gateway/reenvio.py`). Cada trama aceptada se guarda en `datos/cola_central/`
y un hilo la entrega por lotes. Si el enlace cae, la cola crece y se vacía al volver, sin perder ni duplicar nada,
porque la base descarta por `(node_id, seq)`.

```bash
# central: recepción con TLS 1.3 y certificado de cliente obligatorio (mTLS); inserta directo en PostgreSQL
uvicorn central.api:app --host 0.0.0.0 --port 8443 --ssl-certfile central.crt --ssl-keyfile central.key \
        --ssl-ca-certs ca_proyecto.crt --ssl-cert-reqs 2
python -m central.pipeline vivo                    # Silver, Gold y predicción cada 5 min

# gateway
export EDGE_CENTRAL_URL=https://central.inacap.cl:8443
export EDGE_CENTRAL_CA=ca_proyecto.crt EDGE_CENTRAL_CERT=gw01.crt EDGE_CENTRAL_CLAVE=gw01.key
export EDGE_CENTRAL_HUELLA=<sha256 del certificado de la central>   # fijación: openssl x509 -in central.crt -noout -fingerprint -sha256
```

- Abrir solo el puerto 8443/TCP en el firewall de la central.
- El gateway es el **único** equipo con este enlace alternativo. Si se corta, sigue alertando localmente.
- Los certificados los emite una CA propia del proyecto (OpenSSL o `step-ca`), con identificadores de clave (SKI/AKI)
  y SAN del nombre de la central: la verificación estricta de X.509 de Python 3.13+ rechaza certificados sin ellos.
- El estado de la cola (pendientes, último envío, último error) queda en `datos/estado_gateway.json`.
- En el piloto, el gateway y la central son el mismo notebook: no hace falta `EDGE_CENTRAL_URL`, y
  `python -m central.pipeline procesar` carga el Bronze local en la base.

## 5. Nodo sensor (T-Beam ESP32-S3 + SX1262, firmware propio con microReticulum)

Los nodos no usan el firmware RNode: corren **microReticulum** (implementación en C++ de Reticulum) dentro del firmware
del proyecto, que mide, arma la trama y la envía.

**Instalación**

```bash
pip install platformio
cd firmware
pio pkg install -e sensor_supreme        # baja microReticulum (commit fijado), RadioLib, Crypto, microStore…
pio run -e sensor_supreme                # la primera compilación aplica parches/microreticulum_*.patch
```

**Configuración** (`platformio.ini`, entorno del nodo): pegar las dos líneas que imprime `gateway.aprovisionar`.

```ini
[env:sensor_supreme]
build_flags =
    ${env.build_flags}
    -DNODE_ID=1
    -DES_REPETIDOR=0
    -DALTURA_SENSOR_CM=300
    '-DHASH_GATEWAY="<hash de edgeiot.telemetria>"'
    '-DCLAVE_NODO="<clave del nodo 01>"'
```

```bash
pio run -e sensor_supreme -t upload && pio device monitor    # en el monitor: INICIO …, RUTA ok saltos=2, TX seq=…
```

Qué hace en cada ciclo: despierta, mide, arma la trama, pide ruta si no la tiene, envía, guarda rutas e identidades
en LittleFS (`RNS_PERSIST_PATHS`, `RNS_PERSIST_KNOWN_DESTINATIONS`) y se apaga (powerTimer, Etapa 3). Si no hay
ruta, la trama queda en la cola de pendientes y sale en el ciclo siguiente.

## 6. Repetidor (T-Beam, el mismo firmware con transporte)

```ini
[env:repetidor_supreme]
build_flags =
    ${env.build_flags}
    -DNODE_ID=2
    -DES_REPETIDOR=1           # activa el transporte de Reticulum: reenvía los paquetes de los sensores
    -DTIENE_VIBRACION=0
    '-DHASH_GATEWAY="…"'
    '-DCLAVE_NODO="<clave del nodo 02>"'
```

- Escucha siempre (no duerme ni lleva powerTimer). Batería LiFePO4 con panel (Etapa 3).
- No descifra lo que reenvía: solo lee la cabecera y busca la ruta.
- Envía un latido cada 15 min (`FLAG_REPETIDOR`) para que el gateway vea su batería y su enlace.
- Lleva **solo telemetría**: el canal comunitario abierto del anteproyecto se eliminó (diagnóstico §2: un canal
  half-duplex compartido se satura y bloquea la trama de alerta).

## 7. Adaptaciones de Reticulum para este caso

| Decisión | Dónde | Motivo |
|---|---|---|
| Sin IFAC en la malla LoRa | `rns_gateway.py` | la versión fijada de microReticulum no implementa IFAC: activarlo dejaría fuera a los nodos. La autenticidad la da el MAC por nodo (TRAMA.md §4) |
| Un solo camino a la central: HTTPS con mTLS, no Reticulum | `gateway/reenvio.py` | menos piezas (sin `rnsd` ni IFAC en la central); el enlace cruza Internet y lo protegen mTLS 1.3 y la huella fijada |
| Hash del gateway fijado en los nodos | `HASH_GATEWAY` | sin él, el nodo acepta el primer anuncio de `edgeiot.telemetria` (TOFU), y un equipo ajeno podría hacerse pasar por gateway. En terreno debe ir siempre fijado |
| `PROVE_APP` (prueba solo de las tramas críticas) | `rns_gateway.py` (`pedir_prueba`) | cada prueba es otro paquete en el aire: solo la piden el cable cortado y el geófono rojo, que el nodo reintenta hasta 3 veces |
| Anuncios espaciados | nodo 6 h, gateway 30 min | cada anuncio ocupa el canal; las rutas se guardan en flash |
| Parche de almacenes en nodos extremos | `firmware/parches/` | microReticulum solo iniciaba la tabla de rutas en nodos con transporte; sin el parche un sensor no recordaba la ruta ni la identidad del gateway |
| Un solo canal y un demodulador | SX1262 | el gateway oye un paquete a la vez: por eso el modo rápido sube a 1 por minuto, no a 1 por segundo |
| Límite de tiempo en el aire (opcional) | `airtime_limit_long` / `airtime_limit_short` de la `RNodeInterface` | Chile no exige ciclo de trabajo en 915 MHz, pero conviene un tope propio (p. ej. 10 %) para no saturar la malla |

## 8. Simulación en el PC (sin radios)

El mismo firmware se compila para PC y habla con el gateway Python por un aire virtual (`simulacion/medio_lora.py`),
que reemplaza a la `RNodeInterface` por la `LoRaVirtualInterface` (`gateway/rns_interfaces/`).

```bash
# Linux o WSL (Ubuntu)
sudo apt install build-essential cmake git python3-venv
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt     # incluye rns
cmake -S firmware -B firmware/build && cmake --build firmware/build -j8
.venv/bin/python -m simulacion.lanzar --horas 2 --factor 60
```

## 9. Verificación y problemas comunes

```bash
rnstatus                        # interfaces del gateway o la central: arriba/abajo, tráfico, RSSI de la RNode
rnpath <hash>                   # ruta conocida hacia un destino (p. ej. el de un nodo anunciado)
rnprobe edgeiot.telemetria <hash>   # no sirve con el gateway: solo prueba las tramas críticas de los nodos (PROVE_APP)
```

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| El nodo registra `SIN_RUTA` siempre | parámetros de radio distintos, o el repetidor sin transporte | igualar frecuencia, BW, SF y CR; compilar el repetidor con `ES_REPETIDOR=1` |
| `MAC inválido` en la cuarentena | clave del nodo no corresponde a la maestra del gateway | `python -m gateway.aprovisionar` y volver a grabar el nodo |
| `nodo N no registrado` | `node_id` que no está en `config.NODOS` | agregarlo a `config.NODOS` |
| El gateway no arranca en terreno | usa la clave maestra de prueba | definir `EDGE_CLAVE_MAESTRA` y reaprovisionar |
| `ERROR el hash del gateway no corresponde` | el gateway cambió de identidad | restaurar `identidad_gateway` o reaprovisionar los nodos |
