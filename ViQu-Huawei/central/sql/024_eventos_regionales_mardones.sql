-- Eventos documentados de la Región de Coquimbo, 1992–2017, del catastro de flujos de detritos de:
--   Mardones, P. (2019). Análisis estadístico de precipitaciones desencadenantes de flujos de detritos en la Región de
--   Coquimbo. Memoria para optar al título de Geóloga, Departamento de Geología, Universidad de Chile.
--   (PDF en la raíz del repositorio; tabla 5.1, p. 44, y descripción de eventos, pp. 33–35.)
-- El catastro se basa en el de remociones en masa del SERNAGEOMIN (Alfaro et al., 2018). En la columna fuente va la
-- referencia primaria de cada evento, tal como la cita la memoria.
--
-- UBICACIÓN: la memoria da la localidad, no las coordenadas del flujo. Las coordenadas son las de la localidad nombrada
-- (aproximadas, a ±5 km), suficientes para el radio de 25 km con que se cruzan con las estaciones de CEAZA-Met
-- (config.HISTORICO["radio_evento_km"]). Los eventos de 1992 y 1997 son anteriores a la red CEAZA-Met (2004): quedan
-- registrados, pero no tienen lluvia horaria con que compararlos.
INSERT INTO historico.evento (fecha, lugar, comuna, lat, lon, tipo, confianza, fuente, url, nota) VALUES
  ('1992-03-24', 'Los Maitenes, valle del río Hurtado', 'Río Hurtado', -30.40, -70.93, 'flujo de detritos', 'oficial',
   'Hauser (2000), citado en Mardones (2019)', NULL,
   'Flujos de barro y detritos de gran volumen por ~23 mm/24 h; viviendas dañadas en Los Maitenes (cuenca del Limarí). Ubicación aproximada: comuna.'),
  ('1997-06-18', 'El Almendral', 'Vicuña', -30.03, -70.71, 'flujo de detritos', 'oficial',
   'SERNAGEOMIN (2015), citado en Mardones (2019)', NULL,
   'Aluvión con 2 muertos, 2 lesionados y 140 albergados (cuenca del Elqui). Ubicación aproximada: localidad.'),
  ('2004-04-23', 'Diaguitas', 'Vicuña', -30.015, -70.645, 'flujo de detritos', 'oficial',
   'Hauser (2004), citado en Mardones (2019)', NULL,
   'Varios flujos por ~80 mm en 3 h (lluvia tipo celda, fundo Primavera); al menos 10 viviendas destruidas. Ubicación aproximada: localidad.'),
  ('2006-02-15', 'Cordón Pajaritos, sureste de Paihuano', 'Paihuano', -30.03, -70.52, 'flujo de detritos', 'oficial',
   'Naranjo y Landon (2006), citado en Mardones (2019)', NULL,
   'Tres flujos entre 17:30 y 18:00 por lluvia convectiva; tardaron 25–30 min en llegar a los poblados; corte del camino D-487. Ubicación aproximada: localidad.'),
  ('2015-03-25', 'Valle del Elqui (Vicuña, Viñitas, Las Lajas, quebrada Marquesa)', 'Vicuña', -30.03, -70.71, 'flujo de detritos', 'oficial',
   'Alfaro et al. (2017); Opazo y Velásquez (2015), citados en Mardones (2019)', NULL,
   'Evento del 24–25 de marzo de 2015: flujos de detritos y barro en quebradas laterales del Elqui y del Limarí. Ubicación aproximada: Vicuña.'),
  ('2017-05-12', 'Valle del Elqui', 'Vicuña', -30.03, -70.71, 'flujo de detritos', 'oficial',
   'Alfaro et al. (2017); Sepúlveda et al. (2017), citados en Mardones (2019)', NULL,
   'Evento del 11 al 13 de mayo de 2017 (el más extendido del catastro): quebradas del Elqui reactivadas. Ubicación aproximada: Vicuña.'),
  ('2017-05-12', 'Monte Patria (cuenca del Limarí)', 'Monte Patria', -30.69, -70.96, 'flujo de detritos', 'oficial',
   'Alfaro et al. (2017); Sepúlveda et al. (2017), citados en Mardones (2019)', NULL,
   'Evento del 11 al 13 de mayo de 2017: crecidas y flujos de detritos con bloques de hasta 3 m. Ubicación aproximada: comuna.'),
  ('2017-05-12', 'Combarbalá (cuenca del Limarí)', 'Combarbalá', -31.18, -71.00, 'flujo de detritos', 'oficial',
   'Alfaro et al. (2017); Sepúlveda et al. (2017), citados en Mardones (2019)', NULL,
   'Evento del 11 al 13 de mayo de 2017. Ubicación aproximada: comuna.'),
  ('2017-05-12', 'Punitaqui (cuenca del Limarí)', 'Punitaqui', -30.83, -71.26, 'flujo de detritos', 'oficial',
   'Alfaro et al. (2017); Sepúlveda et al. (2017), citados en Mardones (2019)', NULL,
   'Evento del 11 al 13 de mayo de 2017. Ubicación aproximada: comuna.'),
  ('2017-06-26', 'Quebradas Arenal y Diaguitas', 'Vicuña', -30.015, -70.645, 'flujo de detritos', 'oficial',
   'SERNAGEOMIN, citado en Mardones (2019)', NULL,
   'Crecida de la quebrada cerca de las 17:51; sin informes oficiales del evento, dos puntos con flujo del SERNAGEOMIN. Ubicación aproximada: localidad.')
ON CONFLICT DO NOTHING;
