-- Opcional: geometría de los equipos con PostGIS (consultas territoriales del informe §3.2). Si la extensión no está
-- instalada, comun/almacen.migrar() lo informa y sigue: la tabla nodo conserva lat/lon.
CREATE EXTENSION IF NOT EXISTS postgis;
ALTER TABLE nodo ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326);
UPDATE nodo SET geom = ST_SetSRID(ST_MakePoint(lon, lat), 4326) WHERE geom IS NULL AND lat IS NOT NULL;
CREATE INDEX IF NOT EXISTS nodo_geom ON nodo USING gist (geom);
