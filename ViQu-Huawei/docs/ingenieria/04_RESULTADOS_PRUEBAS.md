# 04 · Resultados de las pruebas

Parte de la [documentación de ingeniería de software](../INGENIERIA_SOFTWARE.md) de ViQu-Huawei. El plan está en
[03_PLAN_PRUEBAS.md](03_PLAN_PRUEBAS.md).

## 1. Corrida automática del 2026-12-09

| Dato | Valor |
|---|---|
| Fecha | 2026-12-09 |
| Versión del código | rama `ViQu-Huawei-competencia`, commit `4235acd` más los cambios sin commit del 2026-12-09 (control de acceso detrás de un proxy y simulación lanzada desde la consola) y `diseno/`, que no tiene código de la app |
| Comando | `.venv\Scripts\python -m pytest pruebas -q --durations=6 -rs` (desde `ViQu-Huawei/`) |
| Equipo | Windows 11, Python 3.15.0, pytest 9.2.0, PostgreSQL 17 |
| Base de datos | `viqu_huawei_prueba` |
| **Resultado** | **293 aprobadas, 1 omitida, 0 fallidas** |
| Duración | 24,02 s |
| Advertencias | 2: `ConvergenceWarning` de scikit-learn en `test_anidada_con_sklearn_de_punta_a_punta`, que entrena pocas iteraciones a propósito |

### 1.1 Resultado por archivo

Casos recogidos por `pytest --collect-only`. Todos aprobaron salvo la omitida de `test_telemetria.py`.

| Archivo | Casos | Archivo | Casos |
|---|---|---|---|
| `test_almacen_pg.py` | 7 | `test_iotda_sombra.py` | 4 |
| `test_api_v1.py` | 6 | `test_isoterma_operativa.py` | 8 |
| `test_aprovisionar.py` | 3 | `test_kalman.py` | 8 |
| `test_borde_anidada.py` | 4 | `test_monitoreo.py` | 19 |
| `test_central_pg.py` | 3 | `test_normativa.py` | 5 |
| `test_coherencia.py` | 4 | `test_oro_robusto.py` | 3 |
| `test_control_vivo.py` | 7 | `test_perfiles_maqueta.py` | 12 |
| `test_costos.py` | 3 | `test_permisos_roles.py` | 23 |
| `test_credenciales.py` | 7 | `test_red_lora.py` | 8 |
| `test_desfase.py` | 6 | `test_reenvio.py` | 4 |
| `test_dga.py` | 5 | `test_registro_modelos.py` | 7 |
| `test_en_vivo.py` | 4 | `test_reglas.py` | 4 |
| `test_fin_historia.py` | 1 | `test_seguridad.py` | 11 |
| `test_fixtures_contrato.py` | 4 | `test_simulacion_modos.py` | 8 |
| `test_gestion.py` | 5 | `test_sitio.py` | 4 |
| `test_hidro_fases.py` | 10 | `test_telemetria.py` | 34 (1 omitido) |
| `test_historico.py` | 12 | `test_terreno.py` | 8 |
| `test_huawei.py` | 10 | `test_tesista_velocidad.py` | 3 |
| `test_ingesta.py` | 6 | `test_umbral_alerta.py` | 4 |
| `test_vigilancia_silencio.py` | 7 | `test_validacion.py` | 3 |
| | | **Total (40 archivos)** | **294: 293 aprobados, 1 omitido** |

### 1.2 Prueba omitida

| Prueba | Motivo | Qué significa |
|---|---|---|
| `test_telemetria.py:82` (vector cruzado con el firmware) | `sin firmware/build/prueba_telemetria` | La comparación de la trama C++ con la de Python necesita el firmware compilado para PC, que se arma con CMake en Linux (WSL). En este equipo no está compilado, así que **esa compatibilidad no quedó comprobada en esta corrida** |

### 1.3 Pruebas más lentas

| Tiempo | Prueba |
|---|---|
| 6,72 s | `test_reenvio.py::test_mtls_13_con_huella_fijada` |
| 1,51 s | `test_control_vivo.py::test_escritura_atomica_aguanta_lectores_concurrentes` |
| 1,11 s | `test_borde_anidada.py::test_anidada_con_sklearn_de_punta_a_punta` |
| 0,97 s | `test_perfiles_maqueta.py::test_calibrar_perfil_corto` |
| 0,80 s | `test_permisos_roles.py::test_con_usuarios_el_rol_sin_clave_no_sirve` |
| 0,74 s | `test_huawei.py::test_modelo_borde_entrena_con_sklearn` |

Las demás tardan menos de 1 s cada una.

## 2. Evolución de la batería

| Fecha | Hito | Pruebas |
|---|---|---|
| 2026-11-15 | Backend copiado, contrato `/api/v1` y frontend por rol | 163 |
| 2026-11-15 | Corrección de la simulación en los mapas, seguridad y Gestión | 182 |
| 2026-11-16 | Velocidad de la simulación, rol Tesista y primera documentación de ingeniería | 185 (1 omitida) |
| 2026-11-18 a 11-25 | Vistas por rol, acceso real, monitoreo, pérdida de señal, borde con MindSpore, perfiles y maqueta | sin registro intermedio |
| 2026-12-05 | Validación anidada del modelo de borde | 292 |
| 2026-12-05 | Clon limpio sin PostgreSQL (Python 3.12) | 280 (13 omitidas, las que necesitan la base) |
| 2026-12-07 | Corrida de la versión anterior de este documento | 292 (1 omitida) |
| 2026-12-09 | Despliegue en servidor: la recepción de gateways no acepta lo que llega por un proxy; corrida de este documento | 293 (1 omitida) |

Fuente: el registro interno del equipo y los mensajes de commit.

## 3. Pruebas de sistema e interfaz

Se hicieron a mano en las fechas indicadas y están registradas en el registro interno del equipo. **No se repitieron para este
documento.**

| Caso | Fecha | Resultado registrado |
|---|---|---|
| PS-01 Corrida de tormenta a ×60 | 2026-11-15 | El servidor muestra el dato como fresco |
| PS-02 Catástrofe y tormenta a ×300 (`herramientas/probar_corrida.py`) | 2026-11-15 | Pasan sin errores |
| PS-03 Corte del 4G | 2026-11-15 | La troncal pasa a Iridium y la cola crece |
| PS-04 Vistas por rol | 2026-11-15 y siguientes | Las vistas, la feria y el tema claro cargan sin errores; la pantalla del gateway y la franja de decisión se agregaron después |
| PS-05 Cierre del iniciador | 2026-11-15 | Abre y cierra limpio, sin procesos huérfanos |
| PS-06 Puertos solo locales | 2026-11-15 | `lanzador.verificar` lo revisa; PostgreSQL quedó en `localhost` |
| PS-07 Demo sin servidor | 2026-11-15 | Las fixtures cumplen el contrato (`test_fixtures_contrato`) |
| PS-08 Instalación desde un clon | 2026-12-05 | Clon limpio sin PostgreSQL: 280 aprobadas y 13 omitidas, y la validación anidada dio las mismas cifras. **No cubierto:** la instalación completa (PostgreSQL, base y datos) en un equipo nuevo, ni Linux |
| PS-09 Pitch e inglés | 2026-11-19 y 2026-12-05 | Pitch de 5 minutos e interfaz bilingüe agregados; sin registro de una revisión completa de los textos en inglés |
| PS-10 Latencia del borde | 2026-11-20 | CPU de Windows 11: 0,274 ms por inferencia con MindSpore 2.11.0 y 0,011 ms con numpy (lote 1, 1.000 repeticiones); diferencia máxima 1,2 × 10⁻⁷ cm (`benchmark_cpu.json`). **Ascend sin medir** |
| PS-11 Reproducir la validación | 2026-12-05 | Mismas cifras en el equipo de desarrollo y en el clon limpio |

## 4. Validación del modelo de borde

Validación anidada del 2026-12-05 con scikit-learn (la misma red que con MindSpore): 149.567 filas, 59 bloques de
eventos, 3 crecidas simuladas vistas por 2 sensores (6 series). El umbral de cada pliegue se elige solo con pliegues internos.

| Horizonte | Precisión del rojo | Detección del rojo |
|---|---|---|
| 15 min | 93,6 % | 98,1 % |
| 30 min | 96,6 % | 94,4 % |
| 60 min | 84,5 % | 97,4 % |
| 120 min | 69,2 % | 84,0 % |

Por crecida: 4 de las 6 series avisadas antes del rojo (mediana 62,5 min) y ninguna falsa alarma en 112 series sin
rojo. Con solo 3 crecidas, los IC 95 % por bloques son muy anchos (detección a 15 min: 17–100 %): estas cifras **no**
deben presentarse sin el número de crecidas. Las cifras anteriores (98,8 % / 95,1 % a 15 min) eran optimistas y se reemplazaron.

Los registros de las corridas del 2026-12-09 (validación anidada, entrenamiento con MindSpore 2.11 y exportación a
MindIR, inferencia con MindSpore en CPU y demo del pronóstico) están en `paquete/registros/`, con un `LEEME.md` que
explica cada uno. La validación anidada repetida dio las mismas cifras que `metricas_anidada.json`.

## 5. Defectos encontrados y corregidos

| Fecha | Defecto | Causa | Corrección | Prueba que lo cubre |
|---|---|---|---|---|
| 2026-11-15 | Los sensores simulados no aparecían en los mapas | `oro.estado()` fallaba con `vib_nivel` en `None` | Lectura tolerante a `None` y `NaN`; base vacía entrega gris | `test_oro_robusto` |
| 2026-11-15 | Las limpiezas de corridas no borraban nada | El fin de la historia se infería del máximo global | Se lee de `paquete/datos/limite_historia.json` | `test_fin_historia` |
| 2026-11-15 | Cerrar el iniciador apagaba el servidor | El cierre de la ventana mataba los procesos | Servicio desacoplado (`lanzador/servicio.py`) | PS-05 (manual) |
| 2026-11-15 | PostgreSQL escuchaba en todas las interfaces | Configuración por omisión | `listen_addresses = 'localhost'` | PS-06 (manual) |
| 2026-11-19 | Un sensor que dejaba de transmitir no generaba alerta | No había vigilancia de silencios | Alerta por pérdida de señal con riesgo, mantención o «sin confirmar» | `test_vigilancia_silencio` |
| 2026-11-20 | El lanzador de ViQu-Huawei abría el Python de `ViQu/` | Ruta fija a la otra carpeta | Lanzador propio que abre su carpeta | PS-08 |
| 2026-12-05 | Las cifras del modelo de borde eran optimistas | El umbral se elegía con predicciones de todos los pliegues (fuga) | Validación anidada | `test_borde_anidada` |

## 6. Estado frente a los requisitos

| Verificación | Requisitos funcionales | Requisitos no funcionales |
|---|---|---|
| Aprobados con prueba automática | 54 de 64 | 16 de 23 |
| Comprobados a mano o por inspección | 10 | 7 |
| Sin comprobar | parte de RF-71: ruta Ascend | parte de RNF-14 (instalación completa y Linux) y de RNF-22 (latencia en Ascend) |

## 7. Lo que estos resultados no demuestran

- **No hay validación en terreno.** Sensores, radio y gateway son simulados. Aprobar las pruebas no sube el TRL: el
  sistema sigue en TRL 3.
- **La ruta Ascend no está probada.** La inferencia con MindSpore Lite en una NPU y su latencia esperan la placa o
  ModelArts.
- **Los modelos son experimentales.** Se entrenaron con nivel simulado y lluvia real, con 3 crecidas simuladas (6 series de sensor) en la validación
  del borde (ver [DATOS_MODELO.md](../DATOS_MODELO.md) y [HUAWEI.md](../HUAWEI.md) §4).
- **Huawei Cloud no se probó con una cuenta real ni está desplegado.** IoTDA, DCS y RDS se prueban con clientes simulados.
  El despliegue de un comando del repositorio de la competencia (`huawei_cloud/desplegar_ecs.sh`) se probó el
  2026-12-09 en un servidor Ubuntu limpio, no en un ECS; la imagen Docker no se ha construido.
- **Un solo sitio configurado.** Solo Santa Gracia (lluvia); los tipos deshielo, lago glaciar y volcánico se prueban
  con archivos de sitio de prueba, no con un sitio real.
- **Firmware:** el 2026-12-07 se compilaron las 4 variantes de ESP32 (`sensor_supreme`, `repetidor_supreme`,
  `sensor_maqueta`, `sensor_v1_sx1262`) sin errores, con 64 % de la flash; no se ha cargado en una placa.
- **La compatibilidad firmware ↔ gateway** no se comprobó en esta corrida (prueba omitida).
- **No hay prueba de carga ni de usabilidad** con usuarios del COGRID.

## 8. Cómo repetir la corrida

```powershell
cd ViQu-Huawei
.venv\Scripts\python -m pytest pruebas -q --durations=6 -rs
.venv\Scripts\python -m central.modelo_borde --anidada --datos paquete\datos\borde_export\borde_entrenamiento.parquet
.venv\Scripts\python -m herramientas.benchmark_borde --dispositivo CPU
```

Para incluir la prueba omitida, compilar antes el firmware de PC en Linux o WSL:

```bash
cd ViQu-Huawei/firmware && cmake -B build && cmake --build build
```

Guía en inglés para el jurado: [REPRODUCE_EN.md](../../REPRODUCE_EN.md).
