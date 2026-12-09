-- Esquema `historico` (docs/DATOS_MODELO.md §3): datos externos para entrenar y calibrar, separados de la operación.
-- Lo llena herramientas/descarga_ceaza.py (CEAZA-Met). Cada fila apunta al archivo descargado del que salió (sha256).
CREATE SCHEMA IF NOT EXISTS historico;

CREATE TABLE IF NOT EXISTS historico.procedencia (
  sha256      text PRIMARY KEY,
  fuente      text NOT NULL,
  origen      text NOT NULL,          -- URL o archivo
  licencia    text,
  descargado  timestamptz
);

CREATE TABLE IF NOT EXISTS historico.estacion (
  fuente      text NOT NULL,
  codigo      text NOT NULL,
  nombre      text,
  lat         double precision,
  lon         double precision,
  cota_m      double precision,
  institucion text,
  variables   text,
  PRIMARY KEY (fuente, codigo)
);

CREATE TABLE IF NOT EXISTS historico.lluvia_diaria (
  fuente          text NOT NULL,
  codigo          text NOT NULL,
  dia             date NOT NULL,
  mm              double precision,
  completitud_pct integer,            -- % de registros del día que tenía la estación
  sha256          text REFERENCES historico.procedencia (sha256),
  PRIMARY KEY (fuente, codigo, dia)
);

CREATE TABLE IF NOT EXISTS historico.lluvia_horaria (
  fuente          text NOT NULL,
  codigo          text NOT NULL,
  ts              timestamptz NOT NULL,   -- inicio de la hora
  mm              double precision,
  completitud_pct integer,
  sha256          text REFERENCES historico.procedencia (sha256),
  PRIMARY KEY (fuente, codigo, ts)
);
CREATE INDEX IF NOT EXISTS lluvia_horaria_ts ON historico.lluvia_horaria USING brin (ts);
