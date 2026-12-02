-- Generado por Andamio: crea lo que falte del esquema de la app.
-- Idempotente: corre en cada arranque.
CREATE SCHEMA IF NOT EXISTS "__ESQUEMA__";

-- Columnas agregadas después de crear la tabla (aditivo, como al publicar en Andamio).

-- Índices para ?buscar= (pg_trgm; sin la extensión, la búsqueda funciona sin índice).
