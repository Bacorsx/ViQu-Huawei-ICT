# Literature read in full / Registro de lectura completa

ViQu's design choices (sensors, radio, thresholds, model, alert rules) are checked against published studies. This
folder is the public record of that review.

- **625 studies read in full** (open-access full text), 1,016 study–component pairs judged. 11 more studies were
  fetched but their text was unusable and are not counted.
- Final judgement per pair: supports 45 · partial 721 · does not support 11 · not relevant 239. The judgement is
  stricter than the abstract-based one: it changed in 539 pairs after reading the full text.
- `lectura_completa.csv`: one row per study and component — `pieza` (component code, table below), `doi`, `titulo`,
  `anio`, `metodo`, `lugar`, `juicio_final` (respalda / parcial / no_respalda / no_pertinente), `uso` (how it applies
  to ViQu) and `resultado` (the finding, in our words).
- Full texts are not included (copyright); every row has its DOI.

Se leyeron completos 625 estudios de acceso abierto (11 más se descargaron con texto inválido y no se cuentan). El
juicio final por pieza es más estricto que el del resumen: cambió en 539 de 1.016 pares. Columnas y códigos arriba y
abajo.

## Por pieza

| Pieza | Nombre | Leídos | Respalda | Parcial | No respalda | No pertinente |
|---|---|---|---|---|---|---|
| H9 | Umbral regional logístico de Mardones (2019) | 30 | 0 | 22 | 0 | 8 |
| U13 | Regla del simulador: ≥ 9 mm en 1 h con suelo cargado | 26 | 0 | 22 | 0 | 4 |
| S9 | Ultrasónico HC-SR04 de la maqueta | 25 | 6 | 15 | 0 | 4 |
| S2 | Ultrasónico JSN-SR04T de respaldo + DS18B20 | 24 | 2 | 16 | 0 | 6 |
| U11 | Humedad de saturación 44 % | 23 | 0 | 15 | 0 | 8 |
| X14 | Lluvia por enlaces de microondas celulares | 23 | 0 | 23 | 0 | 0 |
| C2 | Malla multisalto Reticulum sobre LoRa | 22 | 0 | 22 | 0 | 0 |
| H7 | Mann-Kendall (fuera de línea) | 22 | 2 | 20 | 0 | 0 |
| U4 | Vibración: 40 / 250 µm/s (RMS) | 22 | 0 | 19 | 0 | 3 |
| U5 | El geófono solo nunca da rojo | 22 | 4 | 15 | 0 | 3 |
| S4 | Geófono SM-24 + ADS1115 (vibración del suelo) | 21 | 4 | 17 | 0 | 0 |
| U14 | Horizontes 15–120 min (Tc de quebradas 15–60 min) | 21 | 0 | 17 | 1 | 3 |
| L2 | Sistema de alerta temprana completo (cuatro pilares) | 20 | 0 | 18 | 0 | 2 |
| C1 | LoRa 915 MHz, SF10, BW 125 kHz, 17 dBm | 19 | 0 | 18 | 0 | 1 |
| C6 | Límite SUBTEL p.i.r.e. ≤ 27 dBm (915–928 MHz) | 19 | 0 | 0 | 0 | 19 |
| H4 | Tiempo de concentración, fórmula de California/Kirpich | 19 | 0 | 16 | 1 | 2 |
| H5 | Razón de Melton y clasificación de Wilford | 19 | 1 | 13 | 0 | 5 |
| M10 | Entrenamiento con tormentas reales CEAZA-Met y nivel simulado | 19 | 0 | 16 | 0 | 3 |
| U3 | Semáforo por lluvia: 5 / 12 mm en 1 h | 19 | 0 | 18 | 0 | 1 |
| S5 | Cable de ruptura (trip wire) | 18 | 3 | 2 | 0 | 13 |
| X6 | Lluvia satelital o de radar (IMERG, nowcasting) | 18 | 0 | 15 | 3 | 0 |
| C5 | Registro de alertas encadenado con HMAC-SHA256 | 17 | 0 | 1 | 0 | 16 |
| S3 | Pluviómetro de balancín 0,2 mm/pulso | 17 | 3 | 9 | 0 | 5 |
| C3 | Trama de 24 B con MAC por nodo (HMAC) y seq monotónico | 16 | 1 | 13 | 0 | 2 |
| C7 | Ciberseguridad y encuadre legal (Leyes 21.663, 21.459, 21.719) | 16 | 0 | 0 | 0 | 16 |
| M12 | Explicación en el borde con gradientes integrados | 16 | 0 | 5 | 0 | 11 |
| M13 | Umbral F-beta configurable (F1 para rojo, F2 para pre-aviso) | 16 | 0 | 9 | 0 | 7 |
| S10 | Sensor de vibración SW-420 de la maqueta | 16 | 0 | 14 | 0 | 2 |
| S6 | Humedad del suelo capacitiva SEN0193 | 16 | 1 | 7 | 0 | 8 |
| U1 | Semáforo por nivel: amarillo 40 cm, rojo 80 cm | 16 | 1 | 12 | 0 | 3 |
| X11 | Sismómetro de bajo costo (Raspberry Shake, MEMS) | 16 | 0 | 11 | 0 | 5 |
| H6 | Gumbel y períodos de retorno (fuera de línea) | 15 | 0 | 14 | 1 | 0 |
| M9 | Simulador: reservorio lineal con escorrentía variable por humedad | 15 | 0 | 10 | 1 | 4 |
| U8 | «ROJO sin confirmar» si no hay respaldo físico | 15 | 0 | 8 | 0 | 7 |
| X1 | Sensor de presión sumergido (transductor) para nivel | 15 | 0 | 13 | 0 | 2 |
| M3 | Explicabilidad SHAP (TreeExplainer) con jugadores agrupados | 14 | 0 | 14 | 0 | 0 |
| M5 | Umbral de la alerta roja que maximiza F1 | 14 | 0 | 9 | 0 | 5 |
| S1 | Radar de nivel HLK-LD2413 (24 GHz FMCW) | 14 | 0 | 4 | 0 | 10 |
| X5 | Difusión de alertas: cell broadcast, sirenas, SMS | 14 | 0 | 11 | 0 | 3 |
| H8 | Umbrales I-D de Caine (1980) y Guzzetti et al. (2008) | 13 | 0 | 13 | 0 | 0 |
| M1 | Filtro de Kalman de nivel con compuerta de atípicos | 13 | 0 | 12 | 0 | 1 |
| M11 | Modelo de borde MLP (MindSpore → numpy / MindSpore Lite / Ascend) | 13 | 0 | 10 | 0 | 3 |
| M7 | Métricas de alerta: precisión, detección, CSI, PR-AUC | 13 | 3 | 10 | 0 | 0 |
| U12 | Isoterma 0 °C de referencia 2.500 m | 13 | 2 | 8 | 3 | 0 |
| U6 | Cable de ruptura = rojo durante 2 h | 13 | 0 | 3 | 0 | 10 |
| L1 | Apoyo a la decisión, sin aviso a la población (Ley 21.364) | 12 | 4 | 8 | 0 | 0 |
| X3 | Radar Doppler de velocidad superficial (caudal sin contacto) | 12 | 0 | 4 | 0 | 8 |
| H2 | Dirección D8 y área aportante | 11 | 0 | 10 | 0 | 1 |
| X12 | Monitoreo de sedimento (hidrófono, placas de impacto) | 11 | 0 | 11 | 0 | 0 |
| S7 | Energía: powerTimer + LiFePO4 + panel solar | 10 | 0 | 9 | 0 | 1 |
| H10 | Maqueta escalada (perfil maqueta: Torricelli; 15 min = 30 s; 80 cm = 12 cm) | 9 | 0 | 7 | 0 | 2 |
| M2 | XGBoost por horizonte que predice Δnivel | 9 | 1 | 6 | 0 | 2 |
| M6 | Métricas NSE, KGE, PBIAS, MAE | 9 | 1 | 8 | 0 | 0 |
| S8 | Verificación por cámara del ROJO sin confirmar (propuesta) | 9 | 0 | 8 | 0 | 1 |
| X10 | Drones (UAV) para levantamiento del cauce | 9 | 2 | 7 | 0 | 0 |
| X4 | Enlace satelital IoT (Iridium, Swarm, Myriota) | 9 | 0 | 5 | 0 | 4 |
| X7 | Pronóstico meteorológico con IA (p. ej. Pangu-Weather) | 9 | 0 | 9 | 0 | 0 |
| H3 | Orden de Strahler (cauce ≥ 1 km²) | 8 | 0 | 7 | 0 | 1 |
| M14 | Modelo temporal LSTM / TCN (propuesto, brecha B3) | 8 | 0 | 8 | 0 | 0 |
| M4 | Validación por bloques de eventos (GroupKFold) y anidada | 8 | 0 | 8 | 0 | 0 |
| U19 | Pérdida de señal con riesgo = ROJO (vigilancia de silencio) | 8 | 0 | 7 | 0 | 1 |
| X2 | Infrasonido / acústica para detectar flujos | 7 | 1 | 5 | 0 | 1 |
| H1 | Relleno de depresiones priority-flood | 6 | 0 | 4 | 0 | 2 |
| U17 | Representatividad de la lluvia: radio 25 km | 6 | 0 | 4 | 1 | 1 |
| U2 | Semáforo por subida: 10 / 25 cm en 15 min | 6 | 0 | 2 | 0 | 4 |
| X13 | Nivel por reflectometría GNSS (GNSS-IR) | 6 | 0 | 5 | 0 | 1 |
| U16 | Tormenta: ≥ 10 mm y 6 h secas la separan | 5 | 0 | 4 | 0 | 1 |
| X9 | GNSS de bajo costo para deformación de laderas | 5 | 0 | 5 | 0 | 0 |
| C4 | Enlace gateway-central con mTLS 1.3 | 4 | 1 | 2 | 0 | 1 |
| M8 | Comparación con persistencia | 4 | 1 | 2 | 0 | 1 |
| U18 | Modo rápido: subida > 4 cm, lluvia ≥ 0,2 mm, vibración | 4 | 0 | 4 | 0 | 0 |
| U9 | Velocidad del frente de aluvión 5 m/s | 2 | 1 | 1 | 0 | 0 |
| U10 | Celeridad de la onda de crecida 3 m/s | 1 | 0 | 1 | 0 | 0 |
| U7 | Histéresis: 3 lecturas para bajar de nivel | 1 | 0 | 0 | 0 | 1 |
| X8 | Fibra óptica con sensado acústico distribuido (DAS) | 1 | 0 | 1 | 0 | 0 |

## Contradicciones y matices encontrados

- **H6** — Con registros cortos el parámetro de forma de la cola estimada es muy volátil y suele parecer exponencial; la cola real de la lluvia diaria extrema es pesada, por lo que Gumbel subestima los extremos. (forma asintótica media 0,061-0,097) [doi:10.1002/2013wr014211](https://doi.org/10.1002/2013wr014211)
- **X14** — En regiones muy poco pobladas o desérticas la cobertura de telefonía y, por tanto, de enlaces, suele ser inexistente; la densidad sigue a la población.  [doi:10.1002/wat2.1337](https://doi.org/10.1002/wat2.1337)
- **U14** — En cuencas semiáridas de 4 a 29 km2 el Tc medido con lluvia y caudal fue de muchas horas, no de 15 a 60 minutos, lo que contradice ese rango para la cuenca completa. (Tc medio de 11 a 37 horas) [doi:10.1007/s11269-024-03849-1](https://doi.org/10.1007/s11269-024-03849-1)
- **M14** — La red que predice el nivel absoluto desde radar no logra capturar la dinámica y queda muy por debajo de la persistencia. (MSE 39,3 vs 0,73 a 2 h; NSE -0,04) [doi:10.1016/j.ejrh.2025.102571](https://doi.org/10.1016/j.ejrh.2025.102571)
- **X14** — Los cortes completos de señal por atenuación ocurren con mucha más frecuencia que la prevista por radar, y se concentran en las intensidades altas que más importan para alertas de crecida. (8,5 veces más cortes que lo esperado) [doi:10.1029/2022ea002456](https://doi.org/10.1029/2022ea002456)
- **M9** — El artículo no presenta ninguna simulación contra caudales observados, así que no demuestra utilidad en cuencas áridas pese a su título. (0 cuencas y 0 series de datos) [doi:10.1088/1742-6596/1964/2/022017](https://doi.org/10.1088/1742-6596/1964/2/022017)
- **L2** — El artículo se presenta como alerta temprana pero no implementa avisos, umbrales ni respuesta: cubre únicamente la captura y visualización del nivel. (sin dato numérico) [doi:10.11113/aej.v14.20668](https://doi.org/10.11113/aej.v14.20668)
- **U12** — Durante el invierno 2005 la altura de la banda brillante (nivel de fusion) cambio entre tormentas en un rango de miles de metros, por lo que un valor constante no sigue la realidad de cada evento. (600 a 3000 m) [doi:10.1175/2007jhm853.1](https://doi.org/10.1175/2007jhm853.1)
- **X6** — La tormenta convectiva de otoño fue mucho peor pronosticada que la invernal y generó los mayores errores de crecida, lo que limita el valor del nowcasting justo en los eventos de tipo convectivo. (sesgo de caudal 0,54 a 3 h (octubre)) [doi:10.1175/jam2506.1](https://doi.org/10.1175/jam2506.1)
- **U12** — El nivel lluvia-nieve observado varia entre tormentas mucho mas que cualquier diferencia entre sitios, de modo que usar un valor constante no refleja la condicion de cada evento. (918 m (quintil bajo) a 2.776 m (quintil alto); maximos sobre 3.500 m) [doi:10.1175/jhm-d-18-0212.1](https://doi.org/10.1175/jhm-d-18-0212.1)
- **X6** — IMERG a 30 min detecta una fraccion pequena de los eventos observados en los Andes, y el error se debe sobre todo a precipitacion perdida. (POD 20-25 %; FAR 25-33 %; HSS 0,22-0,28) [doi:10.1175/jhm-d-20-0114.1](https://doi.org/10.1175/jhm-d-20-0114.1)
- **X6** — La serie de 30 min reproduce mal el promedio de los pluviometros: subestima el total y la correlacion es baja. (subestimacion 40-70 %; KGE -0,47 a -0,11; r 0,29-0,36) [doi:10.1175/jhm-d-20-0114.1](https://doi.org/10.1175/jhm-d-20-0114.1)
- **X6** — Contra pluviómetros chilenos la correlación diaria de varios productos es muy baja, lo que limita su uso para alerta temprana a escala local. (correlación mediana de 0,18 en MERRA-2 y CHIRPS) [doi:10.1175/jhm-d-25-0035.1](https://doi.org/10.1175/jhm-d-25-0035.1)
- **X6** — La habilidad cae con fuerza cuando el plazo supera el tiempo de concentración de la cuenca, y en cuencas pequeñas (menos de unos 200 km2) el desempeño es muy irregular a 1 h, lo que limita el uso en quebradas. (caída para plazo/tc >1; estable con área >=200 km2 (E y CC >0,9)) [doi:10.1175/jhm514.1](https://doi.org/10.1175/jhm514.1)
- **X12** — Con tasas de transporte altas el hidrófono no cuenta bien los pulsos por saturación, justo el régimen de un flujo de detritos; se propone registrar la energía acústica, que necesita un registrador con más memoria. (energía acústica integrada en ventanas de 5 min) [doi:10.13101/ijece.4.43](https://doi.org/10.13101/ijece.4.43)
- **X9** — Más muestreo y más constelaciones no mejoraron el resultado con sesiones largas, de modo que aumentar la frecuencia no compensa la falta de horas de observación. (mejor RMS a 30 s: 9,0 mm frente a 17,4 mm a 1 s) [doi:10.13168/agg.2022.0011](https://doi.org/10.13168/agg.2022.0011)
- **H10** — Los autores recuerdan que el impacto de la fase sólida tiene una energía varios cientos de veces mayor que el fluido y que no lo midieron, lo que limita cualquier maqueta de agua limpia para representar un aluvión. (sin medición propia) [doi:10.1371/journal.pone.0287848](https://doi.org/10.1371/journal.pone.0287848)
- **H8** — El umbral global de Innes resulta demasiado bajo para esta región: se excede unas 5 veces al año, sin que ocurran tantos flujos. (27 mm; ~5 excedencias al año) [doi:10.14712/23361980.2022.1](https://doi.org/10.14712/23361980.2022.1)
- **U16** — El MIT que mejor explicó el tiempo hasta la escorrentía fue 1 hora, no las 6 h que ViQu usa y que la literatura repite a menudo sin justificar. (R² mayor que 0,8 en todas las parcelas con MIT de 1 h) [doi:10.1515/johh-2016-0024](https://doi.org/10.1515/johh-2016-0024)
- **M14** — En igualdad de entradas y esquema de entrenamiento, la LSTM rindió peor que el MLP en el pronóstico a 6 h. (NSE 0,919 y MAE 4,3 cm (LSTM) frente a 0,955 y 3,1 cm (MLP)) [doi:10.1590/2318-0331.402620250201](https://doi.org/10.1590/2318-0331.402620250201)
- **C1** — COST-231 Hata, de uso habitual para planificar, falla con nodos bajos punto a punto y subestima mucho la señal, por lo que no conviene usarlo para dimensionar la malla. (error medio de -23,7 dB en rural) [doi:10.17350/hjse19030000200](https://doi.org/10.17350/hjse19030000200)
- **X6** — IMERG subestima de forma sistemática las intensidades de 30 y 60 minutos, las duraciones que importan en una quebrada de respuesta rápida. (errores medios relativos entre -69 % y +56 % para 0,5 y 1 h) [doi:10.17533/udea.redin.20230212](https://doi.org/10.17533/udea.redin.20230212)
- **X6** — Para los extremos de lluvia diaria el producto solo concuerda en una fracción pequeña de las estaciones. (23 % de 76 estaciones con buena concordancia; 48 % sobreestima y 29 % subestima) [doi:10.17533/udea.redin.20230212](https://doi.org/10.17533/udea.redin.20230212)
- **H4** — Las fórmulas de Tc difieren mucho entre sí en la misma cuenca, de modo que un solo valor de Kirpich es poco fiable. (Wuksu-cheon: 65 min (Kirpich) frente a 17,5 min (Kraven I); Donghwa: 181 frente a 67 min) [doi:10.17663/jwr.2014.16.1.125](https://doi.org/10.17663/jwr.2014.16.1.125)
- **H4** — Kirpich, deducida para cuencas agrícolas, produce velocidades medias demasiado bajas en subcuencas y por eso peaks más pequeños. (velocidades de 0,04 a 0,9 m/s en subcuencas frente a 1,6 a 4,5 m/s del método continuo) [doi:10.17663/jwr.2014.16.1.125](https://doi.org/10.17663/jwr.2014.16.1.125)
- **M10** — En el evento del Mar Negro el aumento de datos no cambió el error, así que su beneficio no es general. (RMSE 0,2789 vs 0,2681–0,2850) [doi:10.2166/hydro.2024.235](https://doi.org/10.2166/hydro.2024.235)
- **S2** — El nivel de río de este prototipo se midió con un lidar TFmini Plus y no con ultrasonido, y los autores recomiendan a futuro un sensor impermeable y una caja de protección. (umbrales de 35 a 25 cm y menos de 25 cm) [doi:10.30880/ijie.2023.15.03.026](https://doi.org/10.30880/ijie.2023.15.03.026)
- **X6** — Con IMERG Final sin calibrar, la intensidad en media hora resultó demasiado baja y los caudales pico simulados no explican la magnitud de los daños en las seis cuencas.  [doi:10.30955/gnj.003905](https://doi.org/10.30955/gnj.003905)
- **U1** — Las estaciones de nivel más cercanas al origen se perdieron sin llegar a su umbral de aviso: una a 27 % y otra a 87 % del nivel de alerta, por lo que un semáforo basado en el nivel no habría avisado. Los autores consideran el nivel una variable de detección inadecuada cuando la onda supera a la red de sensores. (27 % y 87 % del umbral) [doi:10.31223/x5hn5h](https://doi.org/10.31223/x5hn5h)
- **X1** — Los autores concluyen que el radar sin contacto es superior para capturar crecidas repentinas en sitios remotos por su robustez y mínimo mantenimiento, y recomiendan combinar ambos sensores. (radar: pico de 4,6 m3/s sin huecos de datos) [doi:10.31926/but.fwiafe.2025.18.67.2.1](https://doi.org/10.31926/but.fwiafe.2025.18.67.2.1)
- **U12** — El nivel de congelación en tormentas de Chile central y norte varía mucho: alrededor de 2.200 m en la mayoría de los frentes fríos y hasta unos 4.000 m en tormentas cálidas, que amplían el área de lluvia hasta cuatro veces. (2.200 a 4.000 m; área x4) [doi:10.3389/feart.2020.00162](https://doi.org/10.3389/feart.2020.00162)
- **U12** — En días de lluvia invernal en Coquimbo la isoterma 0 °C mínima tiene mediana de unos 2.100 a 2.230 m y cuartil superior cercano a 2.490 m, así que fijarla en 2.500 m la ubica en el extremo alto del rango. (1.830-2.490 m (Elqui)) [doi:10.3389/feart.2022.875795](https://doi.org/10.3389/feart.2022.875795)
- **U12** — La variabilidad entre tormentas es grande, por lo que fijar la isoterma anula la información de cada evento. (intercuartil ≈800 m; p95 ≈3.300-3.500 m) [doi:10.3390/atmos11111259](https://doi.org/10.3390/atmos11111259)
- **M11** — Los autores sostienen que los sistemas en la nube son más resilientes a fallas y recomiendan migrar a ellos, en sentido opuesto a depender del cómputo local.  [doi:10.3390/cli11090188](https://doi.org/10.3390/cli11090188)
- **H4** — Las seis fórmulas empíricas probadas, incluida Kirpich, estimaron mal el tiempo de concentración observado: Kirpich quedó por debajo en 8 a 36 min según la cuenca. (Kirpich: NSE -1,75; MAPE 0,39; sesgo medio 18,3 min) [doi:10.3390/f15010186](https://doi.org/10.3390/f15010186)
- **X5** — La alerta por televisión y radio resultó poco útil porque llega cuando la inundación ya está en curso y sin precisión por zona; se pedía aviso con 5 a 7 días de anticipación para proteger cultivos. (5 a 7 días) [doi:10.3390/ijerph182413010](https://doi.org/10.3390/ijerph182413010)
- **X6** — En las regiones áridas del norte (Antofagasta, Atacama) la detección fue baja y las falsas alarmas altas (FAR 0,50-0,90 desde Arica hasta Santiago), lo que desaconseja usarlo como gatillo en clima árido. (FAR 0,50-0,90) [doi:10.3390/rs15030573](https://doi.org/10.3390/rs15030573)
- **C1** — Con marea alta, al reducirse el espacio libre entre la antena y el agua, el alcance útil cayó mucho aunque la potencia y el SF12 fueran los máximos. (≈650 m con nodos a 0,3-1 m) [doi:10.3390/s20144034](https://doi.org/10.3390/s20144034)
- **C2** — El diseño con preámbulos largos solo es viable con reportes espaciados; al subir la tasa de mensajes por encima de un umbral las colisiones hunden el PDR, lo que choca con tramas de alerta frecuentes. (PDR cae bajo 6,5 min de intervalo; 52 % a 3 min en nodos con 3 hijos) [doi:10.3390/s23114994](https://doi.org/10.3390/s23114994)
- **U11** — El sensor deja de distinguir incrementos de agua en suelos húmedos porque su salida toca un piso, por lo que el rango fiable queda bajo cerca de 0,25-0,30 m3/m3. (salida mínima ~182-190; límite ~0,25-0,30 m3/m3) [doi:10.3390/s26113291](https://doi.org/10.3390/s26113291)
- **M10** — En la crecida extrema de 2021, mayor que cualquier evento de entrenamiento, el aumento sintético no dio mejora significativa: los modelos basados en datos no extrapolan a lo inédito.  [doi:10.3390/stats7030049](https://doi.org/10.3390/stats7030049)
- **U17** — Con pluviómetros separados 10,5 a 11 km el caudal pico simulado puede errar muy por encima de la red completa (hasta -70 % en pico) [doi:10.3390/w13101381](https://doi.org/10.3390/w13101381)
- **U17** — Eventos convectivos cortos requieren una distancia media de unos 2,6 km entre pluviómetros para error del pico menor de 10 % (2,6 km (52 estaciones)) [doi:10.3390/w13101381](https://doi.org/10.3390/w13101381)
- **U17** — En subcuencas de 10 a 30 km2 la suficiencia solo se logra con distancia de 1,7 km o ni así (1,7 km (109 estaciones)) [doi:10.3390/w13101381](https://doi.org/10.3390/w13101381)
- **H4** — Kirpich subestimó de forma consistente el Tc medido en las cuatro subcuencas áridas (-60 a -75 %) [doi:10.3390/w13192624](https://doi.org/10.3390/w13192624)
- **H4** — Sobreestimar Tc puede llevar a subestimar el caudal de diseño, un sesgo que debe declararse (sin cifra única) [doi:10.3390/w14182847](https://doi.org/10.3390/w14182847)
- **X6** — La correlación diaria entre productos satelitales y pluviómetros fue baja en todos los productos (menor de 0,31) [doi:10.3390/w15010092](https://doi.org/10.3390/w15010092)
- **X6** — IMERG V6 y PERSIANN-CDR detectan la mitad de los eventos pero con muchas falsas alarmas (POD 0,55; FAR mayor de 0,8) [doi:10.3390/w15010092](https://doi.org/10.3390/w15010092)
- **H2** — En la región noroeste (árida) la red extraída fue distorsionada y no coincidió con los ríos reales, aun con DEM más fino.  [doi:10.4314/wsa.v43i3.10](https://doi.org/10.4314/wsa.v43i3.10)
- **U14** — Los tiempos de concentración observados en las seis subcuencas de validación fueron de horas, con valores aproximados de 5 a 26 h, muy por encima de 15-60 min. (aprox. 5 a 26 h (cuencas de 243 a 39.522 km2)) [doi:10.47176/jwss.29.3.42932](https://doi.org/10.47176/jwss.29.3.42932)
- **M11** — el estudio muestra que la pila CANN/vLLM-Ascend para Ascend 910 es inmadura y requiere parches extensos incluso para cargas de trabajo bien financiadas y de gran escala, lo que no se corresponde con un MLP simple exportado a numpy (12 parches de código necesarios; techo de concurrencia ≈4) [doi:10.48550/arxiv.2607.08215](https://doi.org/10.48550/arxiv.2607.08215)
- **C1** — El enlace con línea de vista se volvió casi inutilizable a 1 km (96 % de pérdida de paquetes), muy por debajo de los alcances de varios kilómetros que se citan para LoRa, y sin línea de vista el alcance fue de unos 520 m. (48 de 50 paquetes perdidos a 1 km) [doi:10.51903/elkom.v17i1.1584](https://doi.org/10.51903/elkom.v17i1.1584)
- **X12** — Los autores recuerdan que la calibración de arrastre no sirve directamente para estimar la masa de un flujo de detritos, que es justo el fenómeno que ViQu quiere anticipar.  [doi:10.5194/esurf-5-669-2017](https://doi.org/10.5194/esurf-5-669-2017)
- **X13** — La resolución temporal es lenta: el ajuste recomienda nudos de 1 hora y ventanas de 6 a 24 horas, por lo que no sirve para un aviso de crecida súbita en minutos. (nudos de 1 h) [doi:10.5194/esurf-9-673-2021](https://doi.org/10.5194/esurf-9-673-2021)
- **S3** — A intervalos de 15 min o menos la correlación entre el pluviómetro barato y el de referencia fue muy baja, y sumar varios aparatos mejora menos que alargar el intervalo. (r diario 0,83-0,89 frente a OTT Pluvio) [doi:10.5194/gi-13-163-2024](https://doi.org/10.5194/gi-13-163-2024)
- **X1** — El hielo o la humedad en el tubo de ventilación producen lecturas fuera de rango en eventos fríos o de nieve y pueden dañar el sensor si no hay protección. (lecturas de hasta 4.000 mm con límite de 3.500 mm) [doi:10.5194/gi-4-65-2015](https://doi.org/10.5194/gi-4-65-2015)
- **X7** — Con intensidades altas las redes pierden casi toda la capacidad de acierto, peor que el modelo numérico original, que a su vez sobrepronostica lluvia. (ETS a 5 mm/h de 0,001-0,002 frente a 0,067; sesgo de frecuencia del original 2,0) [doi:10.5194/gmd-16-1467-2023](https://doi.org/10.5194/gmd-16-1467-2023)
- **U3** — El pronóstico numérico desplazó la lluvia hacia el norte y subestimó su volumen, y con ese error el caudal simulado fue unas tres veces menor que el observado en la cuenca más afectada. (caudal simulado 3 veces menor) [doi:10.5194/hess-12-1039-2008](https://doi.org/10.5194/hess-12-1039-2008)
- **X6** — La resolución efectiva es la de la densidad de estaciones o del modelo de reanálisis, de modo que el producto no resuelve tormentas convectivas locales. (80-125 km donde domina el reanálisis; 3 h y 0,25°) [doi:10.5194/hess-21-589-2017](https://doi.org/10.5194/hess-21-589-2017)
- **X6** — Los productos subestiman las tormentas extremas, lo que limita su uso para detectar los picos de lluvia que importan en una alerta. (error en percentil 99,9 diario de hasta 63 mm/d (SM2RAIN)) [doi:10.5194/hess-21-6201-2017](https://doi.org/10.5194/hess-21-6201-2017)
- **H4** — El autor sostiene que la definición clásica de Tc es incorrecta para predecir hidrogramas y que tanto Tc como el tiempo al equilibrio podrían abandonarse en la enseñanza.  [doi:10.5194/hess-24-2655-2020](https://doi.org/10.5194/hess-24-2655-2020)
- **M3** — Los métodos de importancia (ganancia, cobertura, frecuencia, SHAP observacional e intervencional) dieron valores muy distintos para la misma lluvia, de modo que la elección del método es otra fuente de incertidumbre. (5 métodos comparados) [doi:10.5194/hess-25-5839-2021](https://doi.org/10.5194/hess-25-5839-2021)
- **M3** — Entrenar con más datos mejoró el NSE de los modelos pero no aumentó la fracción con explicaciones coherentes; exactitud y plausibilidad no van juntas. (100 modelos por tamaño de muestra (10 %, 20 %, 40 %, 60 %)) [doi:10.5194/hess-25-5839-2021](https://doi.org/10.5194/hess-25-5839-2021)
- **H7** — El autor concluye que Mann-Kendall es la prueba de tendencia menos potente frente a ML y regresión, con una diferencia que crece con la magnitud de la tendencia. (N=30, tendencia mayor: 0,81 (MK), 0,91 (regresión), 0,985 (ML); valores rotulados como error tipo II en la tabla) [doi:10.5194/hess-6-17-2002](https://doi.org/10.5194/hess-6-17-2002)
- **M7** — La exactitud es inútil con eventos raros: un pronosticador que nunca avisa supera al que sí acierta algunas veces. (98,2 % frente a 96,6 % con tasa base de ~2 %) [doi:10.5194/nhess-22-539-2022](https://doi.org/10.5194/nhess-22-539-2022)
- **M7** — F1, Jaccard (equivalente al CSI) y la precisión no descuentan los aciertos por azar y miden desde el ángulo equivocado; la tasa de éxito fracasa en los tres criterios y ni siquiera sirve de desempate. (Peirce/TSS es la única que cumple las 3 condiciones) [doi:10.5194/nhess-22-539-2022](https://doi.org/10.5194/nhess-22-539-2022)
- **H5** — En Biescas el índice (0,28) estaba bajo el rango de flujos de detritos, pero ocurrió un flujo destructivo porque el colapso de diques movilizó sedimentos acumulados, así que el índice solo no anticipa ese riesgo. (R=0,28; 32 de 36 diques) [doi:10.5194/nhess-25-4343-2025](https://doi.org/10.5194/nhess-25-4343-2025)
- **U12** — La isoterma 0 °C cayó a unos 1.500 m tras el 6 de octubre y la línea de nieve se estimó en 2.200-2.400 m al inicio de la lluvia; en la tormenta de enero de 2004 la nieve desapareció bajo unos 1.900-2.000 m. Una cota fija no refleja esta variación. (1.500 a 2.400 m en pocas semanas) [doi:10.5194/nhess-4-519-2004](https://doi.org/10.5194/nhess-4-519-2004)
- **H4** — Ventura reproduce mejor el evento de Keduang que Kirpich (error relativo del caudal punta 9,3 % frente a 256,9 %), de modo que Kirpich no es la opción más cercana a lo observado en cuenca mediana. (RME 9,3 % vs 256,9 %) [doi:10.55003/cast.2022.05.22.001](https://doi.org/10.55003/cast.2022.05.22.001)
- **H4** — Kirpich, desarrollado con cuencas de 0,004 a 0,45 km², requirió un factor de corrección de 0,389 al aplicarse a cuencas de 20 a 800 km², o sea que sin ajuste sobrestima mucho el Tc. (factor 0,389; MAPE 18 %) [doi:10.5539/esr.v7n2p58](https://doi.org/10.5539/esr.v7n2p58)
- **H4** — El método de velocidad NRCS superó a las ocho ecuaciones empíricas, y los autores atribuyen la ventaja a que incluye la rugosidad de Manning. (MAPE 11 % frente a 12-28 %) [doi:10.5539/esr.v7n2p58](https://doi.org/10.5539/esr.v7n2p58)
- **H4** — Las tres fórmulas empíricas subestimaron sistemáticamente el Tc observado; Kirpich fue la de mayor error. (64 % y 82 % de subestimación) [doi:10.5902/2179460x68805](https://doi.org/10.5902/2179460x68805)
- **H4** — Aplicar Kirpich a una cuenca de 1,075 km² queda fuera de su rango de desarrollo; los autores recomiendan fórmulas calibradas con ríos locales.  [doi:10.9798/kosham.2026.26.1.217](https://doi.org/10.9798/kosham.2026.26.1.217)

## Textos inválidos (bajó otra cosa)

- 10.1080/02626667.2022.2079415
- 10.11648/j.ajep.20190801.11
- 10.14419/ijet.v7i3.12.17778
- 10.1553/ess-mmidentifications1
- 10.20965/jdr.2022.p0487
- 10.26905/jeemecs.v7i1.10096
- 10.33395/sinkron.v7i4.11883
- 10.5194/egusphere-2023-2088
- 10.5194/egusphere-2024-2284
- 10.5194/hess-9-431-2005
- 10.64862/ajeg.2025.2sp.25.121
