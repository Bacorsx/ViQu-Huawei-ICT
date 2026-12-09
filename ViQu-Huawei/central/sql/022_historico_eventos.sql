-- Datos de entrada del análisis histórico (central/historico.py), fuera de línea.
--   · lluvia_mensual: totales mensuales de CEAZA-Met (dicen qué años están completos para Gumbel).
--   · evento: aluviones y crecidas DOCUMENTADOS (fecha, lugar y fuente). Son las etiquetas reales con que el programa
--     mide detección y falsas alarmas del umbral de lluvia (informe §10.2; diagnóstico: falsas alarmas). Se agregan desde
--     la capa 2 → «Análisis histórico» o con INSERT; nunca se inventan: cada fila lleva su fuente.
CREATE TABLE IF NOT EXISTS historico.lluvia_mensual (
  fuente          text NOT NULL,
  codigo          text NOT NULL,
  mes             date NOT NULL,              -- primer día del mes
  mm              double precision,
  completitud_pct integer,
  PRIMARY KEY (fuente, codigo, mes)
);

CREATE TABLE IF NOT EXISTS historico.evento (
  id          serial PRIMARY KEY,
  fecha       date NOT NULL,                  -- día del evento (hora de Chile)
  lugar       text NOT NULL,                  -- quebrada o sector
  comuna      text,
  lat         double precision NOT NULL,
  lon         double precision NOT NULL,
  tipo        text NOT NULL CHECK (tipo IN ('flujo de detritos', 'crecida', 'inundación')),
  confianza   text NOT NULL CHECK (confianza IN ('prensa', 'oficial', 'terreno')),
  fuente      text NOT NULL,                  -- quién lo informa
  url         text,
  nota        text,
  registrado  timestamptz DEFAULT now(),
  UNIQUE (fecha, lugar)
);

INSERT INTO historico.evento (fecha, lugar, comuna, lat, lon, tipo, confianza, fuente, url, nota) VALUES
  ('2026-07-18', 'Quebrada Santa Gracia', 'La Serena', -29.893974, -71.170437, 'flujo de detritos', 'prensa',
   'Meganoticias', 'https://www.meganoticias.cl/nacional/527252-video-corte-de-ruta-activacion-de-quebrada-la-serena-coquimbo-18-07-2026.html',
   'Activación de la quebrada con corte de la ruta D-201. Ubicación aproximada: salida de la quebrada (sitio N03).')
ON CONFLICT DO NOTHING;
