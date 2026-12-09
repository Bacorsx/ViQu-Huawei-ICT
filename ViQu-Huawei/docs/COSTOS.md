# Costos y gasto por fase (1, 5 y 10 años)

Modelo en `central/costos.py`; la app lo muestra en **Costos y gasto** (`/costos`), donde se elige la fase y se pueden
cambiar sus supuestos. Todo en CLP con IVA. Las piezas importadas principales están **cotizadas el 2026-11-06** (fuente
y enlace en cada fila de la lista de materiales); lo importado = USD × 990 (dólar observado, 26-10-2026) × 1,35 (envío e
IVA). Obra, instalación, visitas y personal son supuestos a cotizar. No incluye inflación ni valor residual.

## Qué se cuenta

| Categoría | Cómo se calcula |
|---|---|
| Equipos | lista de materiales de cada equipo (docs/HARDWARE.md §7), una vez, el año 1 |
| Obra física e instalación | por equipo (poste en la ladera con dado, tierra, mástil, mano de obra); 0 en el piloto (montaje temporal) |
| Recambios por vida útil | cada pieza se repone al cumplir su vida útil (al inicio del año vida + 1, 2 × vida + 1, …); el cable de ruptura, además, cada vez que un aluvión lo corta |
| Visitas de mantención | quebradas × visitas al año × costo de una visita |
| Conectividad 4G | plan mensual por gateway de terreno (enlace alternativo hacia la central) |
| Servidor y respaldo | mensual (la central); 0 en el piloto (notebook de INACAP) |
| Energía de los gateways | anual por gateway (≈ 10 W continuos) |
| Personal de operación | mensual; 0 en el piloto (equipo de la tesis) |
| Reserva por robos y daños | porcentaje anual del valor de los equipos instalados |

## Fases (valores de referencia, editables en la app)

| Fase | Alcance | Quebradas | Gateways | Obra por sensor | Visitas/año | Personal/mes |
|---|---|---:|---:|---:|---:|---:|
| 1 · Piloto | una quebrada; notebook de INACAP como gateway y central | 1 | 1 (piloto) | 0 | 4 | 0 |
| 2 · Comuna | quebradas secundarias de una comuna (Vicuña) | 6 | 2 | 280.000 | 2 | 250.000 |
| 3 · Comuna y aledañas | + comunas que comparten límite | 18 | 5 | 280.000 | 2 | 600.000 |
| 4 · Región | 15 comunas de Coquimbo | 45 | 12 | 280.000 | 2 | 1.500.000 |

Cada quebrada lleva 2 nodos sensores (cabecera y salida) y 1 repetidor, con los sensores que recomienda el diagnóstico.

## Resultado con los valores de referencia

| Fase | Inversión inicial | Operación/año | Total 1 año | Total 5 años | Total 10 años | Por quebrada al año (10 años) |
|---|---:|---:|---:|---:|---:|---:|
| 1 · Piloto | 950.380 | 287.519 | 1.247.799 | 2.509.459 | 4.688.184 | 468.819 |
| 2 · Comuna | 10.782.838 | 5.125.142 | 15.994.380 | 37.342.452 | 67.740.500 | 1.129.009 |
| 3 · Comuna y aledañas | 31.733.785 | 13.570.689 | 45.617.674 | 102.623.942 | 184.674.672 | 1.025.971 |
| 4 · Región | 79.027.098 | 35.274.355 | 115.219.453 | 263.648.153 | 475.993.276 | 1.057.763 |

Lectura: desde la fase 2 el costo lo dominan la obra física, la instalación y el personal, no la electrónica. El
piloto es barato porque usa el notebook y la red de la sede y lo opera el equipo de la tesis.

El conjunto de una quebrada (2 sensores + 1 repetidor) cuesta 852.230 con la cotización y supera el tope de 500.000: el equipo decidió
seguir la recomendación del especialista (docs/HARDWARE.md §7).
