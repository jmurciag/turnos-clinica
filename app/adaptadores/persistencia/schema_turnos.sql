-- schema_turnos v2 (v2: columna paciente.correo; el índice único lo crea migracion_correo)
SELECT pg_advisory_xact_lock(hashtext('__ESQUEMA__.schema_turnos'));
CREATE SCHEMA IF NOT EXISTS "__ESQUEMA__";

CREATE TABLE IF NOT EXISTS "__ESQUEMA__".medico (
    id BIGSERIAL PRIMARY KEY,
    nombre TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS "__ESQUEMA__".paciente (
    id BIGSERIAL PRIMARY KEY,
    nombre TEXT NOT NULL,
    keycloak_sub TEXT NOT NULL UNIQUE
);

ALTER TABLE "__ESQUEMA__".paciente ADD COLUMN IF NOT EXISTS correo TEXT;

CREATE TABLE IF NOT EXISTS "__ESQUEMA__".horario_agenda (
    id BIGSERIAL PRIMARY KEY,
    medico_id BIGINT NOT NULL REFERENCES "__ESQUEMA__".medico(id),
    inicio TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_horario_medico_inicio UNIQUE (medico_id, inicio),
    CONSTRAINT uq_horario_id_medico UNIQUE (id, medico_id)
);

CREATE TABLE IF NOT EXISTS "__ESQUEMA__".turno (
    id BIGSERIAL PRIMARY KEY,
    horario_id BIGINT NOT NULL,
    medico_id BIGINT NOT NULL,
    paciente_id BIGINT NOT NULL REFERENCES "__ESQUEMA__".paciente(id),
    estado TEXT NOT NULL CHECK (estado IN ('activo', 'cancelado', 'reprogramado')),
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT fk_turno_horario FOREIGN KEY (horario_id, medico_id)
        REFERENCES "__ESQUEMA__".horario_agenda(id, medico_id),
    CONSTRAINT uq_turno_id_paciente UNIQUE (id, paciente_id)
);

CREATE TABLE IF NOT EXISTS "__ESQUEMA__".idempotencia_reserva (
    paciente_id BIGINT NOT NULL,
    clave TEXT NOT NULL,
    huella_peticion CHAR(64) NOT NULL,
    turno_id BIGINT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT pk_idempotencia_reserva PRIMARY KEY (paciente_id, clave),
    CONSTRAINT fk_idempotencia_turno_paciente FOREIGN KEY (turno_id, paciente_id)
        REFERENCES "__ESQUEMA__".turno(id, paciente_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_turno_horario_activo
    ON "__ESQUEMA__".turno(horario_id) WHERE estado = 'activo';
