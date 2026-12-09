-- Control de calidad de la lluvia de CEAZA-Met (docs/DATOS_MODELO.md §4A). Las tablas guardan lo descargado tal cual;
-- el entrenamiento y la app leen las vistas *_valida, que dejan fuera:
--   · las estaciones de historico.estacion_excluida (p. ej. FJEDDY entrega el acumulado del pluviómetro, no la lluvia
--     de cada período: valores de cientos de miles de mm y negativos al reiniciarse);
--   · valores negativos y sobre el máximo físico plausible para la región: 200 mm/día y 60 mm/h. El récord diario
--     descargado es 299 mm (INIA229, 11-05-2017, misma tormenta en que otras estaciones midieron 100–135 mm): queda
--     fuera de la vista, pero sigue en la tabla. Entre 150 y 200 mm/día la vista lo marca como dudoso.
CREATE TABLE IF NOT EXISTS historico.estacion_excluida (
  fuente  text NOT NULL,
  codigo  text NOT NULL,
  motivo  text NOT NULL,
  PRIMARY KEY (fuente, codigo)
);
INSERT INTO historico.estacion_excluida VALUES
  ('ceazamet', 'FJEDDY', 'el sensor de precipitación entrega el acumulado (contador), no la lluvia de cada período')
ON CONFLICT DO NOTHING;

CREATE OR REPLACE VIEW historico.lluvia_diaria_valida AS
SELECT d.fuente, d.codigo, d.dia, d.mm, d.completitud_pct, d.mm > 150 AS dudoso
FROM historico.lluvia_diaria d
WHERE d.mm BETWEEN 0 AND 200
  AND NOT EXISTS (SELECT 1 FROM historico.estacion_excluida x WHERE x.fuente = d.fuente AND x.codigo = d.codigo);

CREATE OR REPLACE VIEW historico.lluvia_horaria_valida AS
SELECT h.fuente, h.codigo, h.ts, h.mm, h.completitud_pct
FROM historico.lluvia_horaria h
WHERE h.mm BETWEEN 0 AND 60
  AND NOT EXISTS (SELECT 1 FROM historico.estacion_excluida x WHERE x.fuente = h.fuente AND x.codigo = h.codigo);
