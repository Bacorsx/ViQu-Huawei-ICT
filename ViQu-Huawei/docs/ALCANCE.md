# Alcance: Núcleo, Complementario y Exploratorio

El diagnóstico pidió separar lo que sostiene la tesis de lo que la acompaña, para no confundir el camino productivo con
herramientas de prueba o ideas a futuro. Este documento clasifica **cada parte del repositorio** con ese criterio.

| Categoría | Criterio | ¿Va a terreno? |
|---|---|---|
| **Núcleo** | Sin esto no hay sistema: medir, transmitir, alertar, guardar, predecir y mostrar al operador | sí |
| **Complementario** | Sirve para construir, probar o documentar el núcleo, pero el sistema funciona sin ello | no |
| **Exploratorio** | Análisis o fuente que no entra al camino de la alerta; queda apagado o fuera del código | no |

## Núcleo

| Componente | Archivos | Informe |
|---|---|---|
| Firmware del nodo sensor y del repetidor (radar + respaldo, pluviómetro, cable, geófono, humedad, powerTimer) | `firmware/src/`, `firmware/lib/{hal,hal_esp32,sensores,telemetria,radio_lora}/` | §3.1, OE1 |
| Trama de 24 B con MAC por nodo | `comun/telemetria.py`, `firmware/lib/telemetria/` ([TRAMA.md](TRAMA.md)) | §3.1 |
| Malla LoRa sobre Reticulum (solo nodos, repetidor y gateway) | microReticulum en el firmware, `gateway/rns_gateway.py` ([RETICULUM.md](RETICULUM.md)) | §3.1 |
| Verificación en el gateway: MAC, `seq` monotónico, deduplicación | `gateway/ingesta.py` | §3.2 |
| Capa crítica: Kalman + semáforo con histéresis + coherencia del rojo + registro firmado | `comun/kalman.py`, `comun/reglas.py`, `gateway/capa_critica.py`, `comun/auditoria.py` | §3.2, §6.1 |
| Almacenar y reenviar al único enlace alternativo (HTTPS con mTLS 1.3) | `gateway/reenvio.py` | §9.1 |
| Base única PostgreSQL y capas Bronze → Silver → Gold | `comun/almacen.py`, `central/sql/`, `central/carga.py`, `central/silver.py`, `central/gold.py` | §7 |
| Modelo XGBoost por horizonte (15–120 min) con SHAP y umbral de precisión ≥ 90 % | `central/modelo.py`, `central/validacion.py` | §6.4, §6.5, §10 |
| App del operador (Streamlit) y API REST | `visualizacion/`, `central/api.py` | §3.3, §8 |
| Parámetros del sistema y encuadre legal | `config.py` ([NORMATIVA.md](NORMATIVA.md)) | §9 |

## Complementario

| Componente | Archivos | Para qué |
|---|---|---|
| Simulación por lotes (escenario físico + enlace LoRa) | `simulacion/escenario.py`, `hidrologia.py`, `red.py`, `lote.py` | genera la historia de entrenamiento y prueba el flujo completo sin hardware |
| Red con el firmware real en el PC | `simulacion/lanzar.py`, `medio_lora.py`, `firmware/lib/{hal_sim,radio_virtual}/`, `gateway/rns_interfaces/` | prueba el mismo código C++ del nodo antes de cargarlo en la placa |
| Historiales de lluvia para entrenar | `herramientas/descarga_ceaza.py`, `central/historico.py` (respaldo sin base: `herramientas/historial_lluvia.py`) | lluvia de CEAZA-Met 2004–2026; el programa elige una tormenta real por evento regional del entorno del piloto |
| Análisis histórico (fuera de línea) | `central/historico.py`, `visualizacion/historico.py`, `central/sql/022_historico_eventos.sql` | tormentas, Gumbel y Mann-Kendall (§6.2, §6.6), umbral de lluvia frente a eventos documentados (§10.2) |
| Aprovisionamiento de claves | `gateway/aprovisionar.py`, `comun/credenciales.py` | deriva la clave de cada nodo desde la maestra |
| Cumplimiento SUBTEL | `herramientas/generar_qr_subtel.py`, `docs/cumplimiento_subtel/` | código QR y Declaración de Conformidad |
| Pruebas | `pruebas/` (contra `red_alerta_prueba`), `firmware/pruebas/` | |
| Lanzador | `Abrir app.exe` (`lanzador/`), `lanzador/Abrir en consola.cmd`, `abrir_app.sh`, `visualizacion/abrir.py` | abre la app con un doble clic |
| Docker | `Dockerfile`, `docker-compose.yml` | opcional |
| Grafo de Obsidian | `herramientas/generar_grafo.py` → `../grafo_crea/` | navegar el código |
| Secure Boot v2 y Flash Encryption | `firmware/SEGURIDAD.md` | procedimiento documentado; **no se ejecuta** (quema eFuses, irreversible) |

## Exploratorio (fuera del camino de la alerta)

| Qué | Estado | Por qué |
|---|---|---|
| Mann-Kendall (tendencia del nivel en vivo) | en el código, **apagado** (`config.EXPLORATORIO["mann_kendall"] = False`) | describe el pasado; no ayuda a decidir una alerta en minutos. Sí se usa sobre la lluvia anual en el análisis histórico |
| Gumbel / períodos de retorno (§6.2) | solo en el análisis histórico fuera de línea (`central/historico.py`) | da contexto («este evento es de 25 años») con las series de CEAZA-Met; no decide alertas |
| Método racional (§6.3) | eliminado | pide coeficientes de escorrentía por cuenca que no están medidos |
| GPM/IMERG, Sentinel-2, ALOS PALSAR (§5.2) | eliminados | IMERG llega con ~4 h de retraso; en operación el sistema no usa datos externos |
| PostGIS | opcional (`central/sql/011_postgis.sql` se salta si no está) | el piloto tiene 4 equipos: lat/lon basta |
| Pronóstico meteorológico, isoterma, CAP, canal comunitario, VHF | eliminados | otro proyecto o fuera del encuadre de apoyo a la decisión (Ley 21.364) |
| Gemelo digital | otro proyecto | — |

## Lo que se quitó del prototipo anterior (`edge_iot_prototipo/`)

Visor web de cinco ventanas (HTML/JS), demostración con dos PC, despliegue regional en cuatro fases, costos y TCO,
cadena de quebradas, meteorología, canal público y VHF, MinIO/Delta, DuckDB y la carpeta `medallon/`. El prototipo
anterior queda intacto como referencia.
