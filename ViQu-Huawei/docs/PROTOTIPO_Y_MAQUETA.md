# Prototipo Huawei y maqueta de demostración: especificación completa

Rama `ViQu-Huawei`. Para la línea Innovation de Huawei ICT Competition 2026-2027:
- final nacional en línea en febrero;
- regional de América Latina en marzo;
- final global en Shenzhen en mayo de 2027.

Responde a las brechas A1–A4 y B1–B2 de `Investigacion/11_Plan_Competencia/BRECHAS_Y_PLAN_PARA_GANAR.md`.

> Precios en CLP con IVA. Lo importado se calcula como USD × 990 × 1,35 (envío e IVA), igual que `docs/HARDWARE.md` §7.
> «Cotizado» = precio de una tienda en la fecha indicada. «Referencia» = **a cotizar** en Chile antes de comprar.

---

## 1. Qué debe demostrar (y ante qué criterio del jurado)

| Lo que ve el jurado | Criterio | Pieza |
|---|---|---|
| El agua sube en la maqueta y el semáforo LED pasa de verde a amarillo y a rojo en menos de 1 s desde la trama | funcionalidad | nodo real + gateway Orange Pi + torre LED |
| La pantalla dice «a 30 min: peligro» antes de que el nivel llegue al rojo, y explica por qué | complejidad técnica (IA en Ascend) | modelo de borde en MindSpore Lite / Ascend + gradientes integrados |
| Se corta el cable de ruptura → ROJO inmediato | funcionalidad | cable de ruptura real |
| El «aluvión» apaga el nodo de salida → «ROJO por pérdida de señal» | creatividad | vigilancia de silencio |
| Todo funciona con el router desconectado | beneficio social (resiliencia) | malla LoRa + capa crítica local |
| El aluvión del 18-07-2026 reproducido con lluvia real | beneficio social | modo pitch (escenario catastrófico) |

## 2. Arquitectura del kit de competencia («todo en una caja»)

```
 MAQUETA                                                         GATEWAY (Orange Pi AIpro, Ascend 310B)
 ┌───────────────┐   LoRa 915 MHz                 ┌────────────────────────────────────────────────────────┐
 │ N01 cabecera  │ ── (en Shenzhen: por cable ──► │ RNode (T-Beam por USB) → Reticulum → ingesta (MAC, seq)  │
 │ pluviómetro,  │     coaxial con atenuadores)   │ capa crítica: Kalman + reglas + pérdida de señal (<1 s)  │
 │ geófono       │                                │ modelo de borde: MindSpore Lite en Ascend + explicación  │
 ├───────────────┤                                │ central local (FastAPI + PostgreSQL) + visualizador      │──► pantalla 7" HDMI
 │ N03 salida    │ ─────────────────────────────► │ semáforo LED (GPIO → relés)                              │──► torre LED 12 V
 │ radar, cable  │                                │ (opcional) copia a Huawei Cloud IoTDA                    │
 └───────────────┘                                └────────────────────────────────────────────────────────┘
```

Gateway y central corren en la misma Orange Pi (16 GB de RAM), así que la demo no depende de Internet ni de un
notebook. Variables de entorno: `VIQU_PERFIL=maqueta`, `VIQU_MODO=terreno`, `VIQU_SEMAFORO=gpiod:...`.

## 3. Lista de materiales

### 3.1 Gateway Huawei (obligatorio)

| Componente | Especificación | CLP | Fuente del precio |
|---|---|---:|---|
| **Orange Pi AIpro (8T, 16 GB)** | Ascend 310B: 4 núcleos Arm + NPU de 8 TOPS (INT8); LPDDR4X 16 GB; 2× USB 3.0, USB-C, HDMI, 40 pines GPIO; alimentación por USB-C PD de hasta 20 V / 65 W | 192.500 | USD 144 en AliExpress (CNX Software, 2025). **Verificar el precio actual y si conviene la versión 20T / 24 GB** |
| Fuente USB-C PD 65 W | 20 V / 3,25 A, certificada | 25.000 | referencia |
| microSD 64 GB A2 + SSD USB 128 GB | sistema en la microSD; base y Bronze en el SSD (escritura continua) | 40.000 | referencia |
| RNode | LilyGO T-Beam Supreme 915 MHz con firmware RNode | 80.150 | cotizado (Rokland, 2026-11-06) |
| Antena 915 MHz | 5,8 dBi con cable de 3 m (en terreno); 3 dBi en la maqueta | 15.000 | referencia |
| Pantalla | 7" HDMI 1024 × 600 táctil | 45.000 | referencia |
| Semáforo | torre LED 12 V de 3 colores + módulo de 3 relés (o 3 MOSFET logic-level) + fuente 12 V 2 A | 40.000 | referencia |
| Caja y ventilación | gabinete ventilado con disipador (la NPU calienta) | 15.000 | referencia |
| **Subtotal** | | **452.650** | |

### 3.2 Nodo de salida N03 (completo, el de la tesis)

Igual a `docs/HARDWARE.md` §7 (344.790), más un segundo DS18B20 al aire con protector de radiación para estimar la
isoterma (+3.500): **348.290**.

| Función | Componente | CLP |
|---|---|---:|
| Placa | LilyGO T-Beam Supreme 915 MHz | 80.150 |
| Nivel principal | Radar HLK-LD2413 24 GHz | 24.939 |
| Nivel de respaldo | JSN-SR04T + DS18B20 | 17.734 |
| Temperatura del aire | DS18B20 + protector impreso en ASA | 3.500 |
| Lluvia | Pluviómetro de balancín 0,2 mm (Misol WH-SP-RG) | 26.062 |
| Vibración | Geófono SM-24 + ADS1115 | 97.488 |
| Humedad | SEN0193 sellado con epoxi | 10.879 |
| Detritos | Cable de ruptura | 3.000 |
| Energía | powerTimer + LiFePO4 32650 6 Ah + MPPT + panel 6 W | 45.538 |
| Caja y montaje | IP67, antena 3 dBi, brazo, varios | 39.000 |

### 3.3 Nodo de cabecera N01 (versión maqueta, sin energía solar)

| Componente | CLP |
|---|---:|
| T-Beam Supreme + antena 3 dBi | 86.150 |
| Radar HLK-LD2413 | 24.939 |
| Pluviómetro de balancín | 26.062 |
| Cable de ruptura | 3.000 |
| Powerbank USB 10.000 mAh + caja impresa | 20.000 |
| **Subtotal** | **160.151** |

Sin geófono para bajar el costo: el geófono va solo en un nodo, según el análisis de costos (H3).

### 3.4 Maqueta

| Componente | Especificación | CLP (referencia) |
|---|---|---:|
| Cauce | canal de acrílico de 6 mm, 120 × 20 × 20 cm, con fondo de grava pegada; pendiente regulable de 2 a 6 % | 70.000 |
| **Poza de medición («alcantarilla de la ruta D-201»)** | caja de acrílico de 30 × 20 × 30 cm al final del cauce, con **orificio de salida de 23 mm** y rebalse a 25 cm | 30.000 |
| Estructura | perfil de aluminio 20×20 o madera tratada; 140 × 40 × 80 cm, desarmable en 3 piezas | 45.000 |
| Bomba de caudal base | sumergible de 12 V DC, 30–40 W, 1.000–1.800 L/h, altura ≥ 2 m | 25.000 |
| Control de la bomba | controlador PWM de 12 V 10 A (perilla: normal / intermedio / máximo) | 8.000 |
| «Aluvión» | balde elevado de 20 L con válvula de bola de 1" de apertura rápida, sobre el inicio del cauce | 15.000 |
| Lluvia | bandeja «cuenca» de 50 × 40 cm con arena sobre el pluviómetro de N01; minibomba de 5 V + 4 boquillas de nebulización | 15.000 |
| Estanques | inferior de 60 L (recirculación) + superior de 20 L | 20.000 |
| Mangueras y conexiones | ½" y 1", abrazaderas, llave de paso | 15.000 |
| Seguridad eléctrica | batería de 12 V 7 Ah AGM (la bomba **no** se conecta a 220 V cerca del agua) + fusibles; protector diferencial (RCD) portátil para lo que va a 220 V | 35.000 |
| Bandeja anti-derrames | bajo toda la maqueta, 150 × 50 cm, con borde de 5 cm | 15.000 |
| Paisaje | cerros impresos en 3D o de espuma, carteles «Valle Lambert», «Islón», «Ruta D-201» | 30.000 |
| **Subtotal** | | **323.000** |

### 3.5 Presupuesto total

| Paquete | CLP | Para qué |
|---|---:|---|
| **Mínimo para competir** (gateway Huawei + N03 + maqueta) | **1.123.940** | final nacional y regional |
| + N01 de cabecera (propagación aguas arriba → aguas abajo) | +160.151 | final global (recomendado) |
| + repetidor (terreno, TRL 5) | +162.650 | tesis: instalación temporal |
| **Total recomendado** | **1.446.741** | |

Financiamiento sugerido (`Investigacion/09_Financiamiento`): Fondos Concursables Estudiantiles o Desafío Crea INACAP
para la maqueta y los nodos. Pedir a la ICT Academy de INACAP un kit Ascend en préstamo antes de comprar la Orange Pi.

## 4. Conexiones

### 4.1 Nodo (T-Beam Supreme)

Son las de `docs/HARDWARE.md` §1:
- radar: UART2 en los GPIO 2 y 3;
- JSN-SR04T: GPIO 14 y 15;
- DS18B20: 1-Wire en el GPIO 38, compartido por los dos sensores, cada uno con su dirección única;
- pluviómetro: GPIO 16 + `EXT_INT`;
- cable de ruptura: GPIO 21 con 100 nF a `EXT_INT`;
- ADS1115 (geófono A0–A1 diferencial, SEN0193 en A2) en el bus I²C de los GPIO 42 y 41.

**Para la maqueta:**
- radar a **45 cm** sobre el fondo de la poza, apuntando hacia abajo, con el haz de ±12° libre de paredes. A 45 cm el
  haz cubre un círculo de unos 19 cm: centrarlo en la poza de 30 × 20 cm.
- calibrar el umbral del radar con la poza vacía (§9.5 del manual).

### 4.2 Orange Pi AIpro → semáforo

| Señal | Pin de la Orange Pi (40 pines) | Hacia |
|---|---|---|
| Verde | GPIO libre (a definir con el pinout de la placa) | IN1 del módulo de relés |
| Amarillo | GPIO libre | IN2 |
| Rojo | GPIO libre | IN3 |
| GND | GND | GND del módulo |
| 3,3 V o 5 V | según el módulo | VCC del módulo (lógica) |

- Los relés conmutan los 12 V de la torre de LED.
- La configuración es `VIQU_SEMAFORO=gpiod:gpiochip<N>:verde=<l1>,amarillo=<l2>,rojo=<l3>`; los números de chip y de
  línea salen de `gpioinfo` en la placa.
- Para probar sin hardware: `VIQU_SEMAFORO=consola`.

### 4.3 Radio en Shenzhen (importante)

915 MHz **no es una banda libre en China**: allí LoRa usa 470–510 MHz y la regla para dispositivos de corto alcance es
distinta. **Para la final global no se debe transmitir al aire:**
- conectar cada T-Beam con el RNode por cable coaxial SMA con atenuadores en serie (≥ 60 dB en total, p. ej.
  2 × 30 dB). El enlace LoRa funciona igual y no hay emisión;
- poner terminaciones de 50 Ω en los conectores libres, porque el SX1262 no debe transmitir sin carga.

Atenuadores SMA de 30 dB y 2 W: ≈ $15.000 c/u (referencia). En Chile se transmite normal, cumpliendo SUBTEL (≤ 27 dBm
p.i.r.e.).

## 5. Cómo funciona la maqueta (física)

La poza de medición con orificio es la pieza clave. El nivel sube cuando entra más agua de la que sale, igual que en
una alcantarilla que se tapa. Con un orificio de 23 mm (Cd ≈ 0,6), el nivel de equilibrio es h = (Q / (Cd·a))² / 2g:

| Escenario | Caudal | Nivel de equilibrio | Estado con el perfil maqueta |
|---|---|---|---|
| Normal (bomba al 30 %) | ≈ 0,12 L/s | ≈ 1,2 cm | VERDE |
| Intermedio (bomba al 70 % + lluvia en la bandeja) | ≈ 0,28 L/s | ≈ 6–7 cm | AMARILLO (≥ 6 cm) |
| Catastrófico (bomba al 100 % + balde de 20 L abierto) | 0,42 L/s + pulso de 2–4 L/s durante 5–10 s | sube de golpe a más de 15 cm y rebalsa a 25 cm | ROJO (≥ 12 cm) |

- **Antes de construir, verificar** con la bomba real: el caudal efectivo depende de la altura de bombeo y de las
  mangueras. Se ajusta el diámetro del orificio, no el software.
- El perfil `VIQU_PERFIL=maqueta` (`config.py`) lleva la lógica a esta escala:
  - umbrales de 6 / 12 cm y de 3 / 6 cm de subida en 30 s;
  - lluvia de 1 / 3 mm en la hora;
  - pérdida de señal tras 20 s;
  - radar a 45 cm.
- El **firmware** usa intervalos de 10 s en seco y 5 s en modo rápido con la variante ya definida:
  `pio run -e sensor_maqueta -t upload` (`firmware/platformio.ini`). Hay que poner la clave y el hash del gateway
  igual que en `sensor_supreme`. **Aún no se ha compilado**: este PC no tiene PlatformIO.
- **SF7 en la maqueta:** con SF10, cada trama ocupa ≈ 0,37 s en el aire; con SF7, ≈ 0,06 s.

## 6. Modelo de borde en la Orange Pi (pasos)

1. Grabar la imagen Ubuntu oficial de la Orange Pi AIpro (trae CANN 7.0). Subir a **CANN 8.1.RC1 + MindSpore 2.6.0**,
   la pareja que publica MindSpore para la placa, o a la más nueva que indique su guía (`mindspore.cn`, «OrangePi AIpro
   Development»).
2. Copiar la rama `ViQu-Huawei`; `pip install -r requirements.txt -r requirements-huawei.txt` (con MindSpore y
   MindSpore Lite de la versión de CANN).
3. Copiar la base histórica desde el PC (`paquete/`), o correr `central/carga.py` en la placa.
4. `python -m central.modelo_borde --motor mindspore`: entrena el mismo perceptrón y exporta `borde.npz` + `borde.mindir`.
5. Medir:
   - `VIQU_BACKEND_BORDE=ascend` frente a `numpy`: latencia (campo `ms`), misma salida (diferencia < 0,1 cm);
   - consumo de la placa con un medidor USB-C (W en reposo y con la NPU).
6. Anotar las cifras en `docs/HUAWEI.md` §5 y en la lámina de resultados.

Hoy, con numpy en el PC de desarrollo, una inferencia toma ≈ 0,06 ms y la explicación ≈ 0,2 ms
(`/api/v1/monitoreo/borde`). La NPU se justifica para el modelo temporal (B3) y la visión (B6), no para este
perceptrón. Hay que decirlo así al jurado: la arquitectura está lista para modelos más pesados.

## 7. Guion de la demostración (5 minutos)

> **2026-11-20:** el pronóstico de la IA ya funciona en la escala de la maqueta (perfil `maqueta`) y se ve en la pantalla
> del gateway (`#/gateway`). Para que la IA anticipe, **primero se enciende la lluvia y después se sube la bomba** (como
> en la quebrada: la crecida llega después de la lluvia). Guion ensayable sin hardware con la maqueta virtual:
> `VIQU_PERFIL=maqueta python -m simulacion.maqueta vivo` (`docs/PERFILES_Y_MAQUETA.md` §2).

| Tiempo | Maqueta | Pantalla / semáforo | Qué decir |
|---|---|---|---|
| 0:00–0:40 | quieta | portada | problema: Santa Gracia, 18-07-2026; la red celular cae; las quebradas no tienen sensores |
| 0:40–1:30 | bomba al 30 % | **verde**; franja de decisión: todo normal | arquitectura: nodos solares, LoRa en malla, gateway con Ascend; sin Internet (desconectar el router frente al jurado) |
| 1:30–2:40 | lluvia en la bandeja + bomba al 70 % | **amarillo**; «a 30 min: peligro» con su explicación («lluvia de la última hora +…») | IA explicable en el borde; umbral regional de Coquimbo |
| 2:40–3:40 | abrir el balde (aluvión) | **rojo** en < 1 s; se corta el cable de ruptura | capa crítica determinista: reglas + Kalman, decide en milisegundos |
| 3:40–4:20 | apagar N03 con el interruptor rotulado «el aluvión arrastra el sensor» | **ROJO por pérdida de señal**; «SIN SEÑAL desde…» | la pérdida de señal con riesgo se trata como evidencia; si el repetidor también calla, queda sin confirmar |
| 4:20–5:00 | — | modo pitch: escenario real del 18-07-2026; tarjeta del modelo de borde | apoyo a la decisión (Ley 21.364), costo por quebrada, plan TRL 5–6, código abierto |

**Respaldo** si falla la maqueta: modo pitch de la feria (`?demo#/demo` → «Pitch 5 min», con selector de inglés en
«⋯»). Funciona sin servidor ni red.

## 8. Pruebas de aceptación del kit

| # | Prueba | Criterio |
|---|---|---|
| 1 | De la trama al LED | cambio de color < 1 s desde la recepción (registro del gateway: `ms`) |
| 2 | Escenarios | 10 repeticiones de normal → intermedio → catastrófico sin una falsa alarma ni una omisión |
| 3 | Pérdida de señal | ROJO entre 20 y 30 s después de apagar N03 con riesgo; solo «verificar equipo» sin riesgo |
| 4 | Sin Internet | todo igual con el router apagado |
| 5 | Ascend frente a numpy | misma predicción (± 0,1 cm); latencia anotada |
| 6 | Autonomía del nodo | > 2 h de demo con el powerbank |
| 7 | Armado | menos de 20 min por 2 personas; desarmada cabe en 2 maletas |
| 8 | Seguridad | nada de 220 V a menos de 1 m del agua; RCD probado; bandeja sin fugas en 1 h |

## 9. Calendario de construcción

| Semana | Hardware | Software | Responsable |
|---|---|---|---|
| 1–2 dic | compra de todo (§3); pedir el kit Ascend a la ICT Academy | — | tesista 1 |
| 3–4 dic | nodo N03 en la mesa (TRL 4: `docs/TERRENO.md` §1) | variante de firmware `sensor_maqueta` | tesista 1 |
| 1 ene | Orange Pi: imagen, CANN, MindSpore | modelo de borde en MindSpore; benchmark Ascend | tesista 3 |
| 2 ene | estructura, canal y poza de la maqueta | gateway + central en la Orange Pi | tesista 2 |
| 3 ene | plomería, bombas, lluvia, balde | semáforo GPIO; perfil maqueta afinado con el agua real | tesistas 1 y 2 |
| 4 ene | **examen preliminar** | — | los 3 |
| 1–2 feb | ensayos de aceptación (§8) | modo pitch y guion; video de 3 min | los 3 |
| 3 feb | **final nacional** | — | — |
| mar | N01 de cabecera; coaxial con atenuadores | modelo temporal (B3) | — |

## 10. Riesgos

| Riesgo | Mitigación |
|---|---|
| Agua y electricidad | bomba a 12 V con batería; nada de 220 V cerca; RCD; bandeja |
| La Orange Pi no llega | Ascend en ModelArts para entrenar; gateway en un PC con numpy (mismo resultado) y la Orange Pi como «pieza» cuando llegue |
| El radar «ve» las paredes de la poza | poza más ancha (40 × 30 cm) o montaje a 35 cm; probar en banco con `herramientas/banco/radar.py` |
| Transporte a Shenzhen | maqueta desarmable; bomba y baldes se compran allá si hace falta; LiFePO4 < 100 Wh en cabina; agua local |
| Radio en China | coaxial con atenuadores (§4.3): sin emisión |
| Ruido de la bomba en el geófono | apoyar la bomba sobre goma y el geófono en otro soporte; medir con `herramientas/banco/geofono.py` |
