-- Caudal y altura de la DGA para calibrar el modelo hidrológico con datos reales (docs/DATOS_MODELO.md §2, fila 2).
-- Lo llena herramientas/descarga_dga.py desde los archivos de BNA Consultas o de la respuesta de Transparencia; lo
-- analiza central/historico.py (crecidas por evento: respuesta, recesión, ajuste del reservorio lineal).
ALTER TABLE historico.estacion ADD COLUMN IF NOT EXISTS area_km2 double precision;   -- área de la cuenca (ficha DGA)
ALTER TABLE historico.estacion ADD COLUMN IF NOT EXISTS codigo_bna text;

CREATE TABLE IF NOT EXISTS historico.caudal_horario (
  fuente          text NOT NULL,
  codigo          text NOT NULL,
  ts              timestamptz NOT NULL,       -- inicio de la hora
  caudal_m3s      double precision,           -- promedio de la hora
  caudal_max_m3s  double precision,           -- máximo de la hora
  altura_cm       double precision,
  provisorio      boolean NOT NULL DEFAULT true,   -- dato en línea sin validar por la DGA
  sha256          text REFERENCES historico.procedencia (sha256),
  PRIMARY KEY (fuente, codigo, ts)
);
CREATE INDEX IF NOT EXISTS caudal_horario_ts ON historico.caudal_horario USING brin (ts);

-- Red hidrométrica automática de la DGA en la región, con coordenadas oficiales. Fuente: DMC, «Estaciones automáticas
-- pertenecientes a la red de la DGA» y la ficha de cada estación (climatologia.meteochile.gob.cl, consultado el
-- 2026-11-03; lista de edge_iot_prototipo/regional/estaciones_oficiales.py). El área de cada cuenca se completa desde la
-- ficha de la DGA (sin área no se calcula el coeficiente de escorrentía). El código BNA debe confirmarse con la DGA.
INSERT INTO historico.estacion (fuente, codigo, nombre, lat, lon, institucion, variables, codigo_bna) VALUES
  ('dga', '290010', 'Río Turbio en Varillar', -29.947221, -70.537221, 'DGA', 'caudal', '04308001-6'),
  ('dga', '290011', 'Río Claro en Rivadavia', -29.982499, -70.555555, 'DGA', 'caudal', '04314002-7'),
  ('dga', '290012', 'Río Toro antes Junta Río La Laguna', -29.971110, -70.092777, 'DGA', 'caudal', '04302001-3'),
  ('dga', '300040', 'Río Elqui en Algarrobal', -30.000555, -70.586944, 'DGA', 'caudal', '04320001-1'),
  ('dga', '310029', 'Río Grande en Las Ramadas', -31.015555, -70.584721, 'DGA', 'caudal', '04511002-8'),
  ('dga', '310030', 'Río Cogotí entrada Embalse Cogotí', -31.035833, -71.042221, 'DGA', 'caudal', '04531002-7'),
  ('dga', '310031', 'Río Cogotí en Fraguita', -31.115277, -70.886944, 'DGA', 'caudal', '04530001-3'),
  ('dga', '310032', 'Río Illapel en Las Burras', -31.510555, -70.816111, 'DGA', 'caudal', '04721001-1'),
  ('dga', '310033', 'Río Illapel en Huintil', -31.565555, -70.965555, 'DGA', 'caudal', '04723001-2'),
  ('dga', '310034', 'Río Illapel en El Peral', -31.668610, -71.255555, 'DGA', 'caudal', '04726001-9'),
  ('dga', '310035', 'Río Chalinga en La Palmilla', -31.699444, -70.716388, 'DGA', 'caudal', '04712001-2'),
  ('dga', '310036', 'Río Choapa en Salamanca', -31.815555, -70.932499, 'DGA', 'caudal', '04711001-7'),
  ('dga', '310037', 'Río Cuncumén antes Junta Choapa', -31.877499, -70.616388, 'DGA', 'caudal', '04704001-9'),
  ('dga', '310038', 'Estero Pupío en El Romeral', -31.951111, -71.074999, 'DGA', 'caudal', '04810001-5'),
  ('dga', '310039', 'Río Choapa en Cuncumén', -31.969166, -70.589999, 'DGA', 'caudal', '04703002-1')
ON CONFLICT DO NOTHING;
