"""Adaptadores SQL de turnos y pacientes (consultas parametrizadas, nombres sin cualificar)."""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dominio.errores_turnos import (ConflictoClaveIdempotencia, ConflictoCorreoPaciente,
                                         ConflictoSlotActivo)
from app.dominio.turnos import ClaveReserva, Horario, Turno

_COLUMNAS_TURNO = """t.id, t.horario_id, t.medico_id, t.paciente_id, h.inicio, t.estado
    FROM turno t JOIN horario_agenda h ON h.id = t.horario_id"""


def _turno(fila) -> Turno:
    return Turno(id=fila[0], horario_id=fila[1], medico_id=fila[2], paciente_id=fila[3], inicio=fila[4],
                 estado=fila[5])


class RepositorioPacientesSql:
    def __init__(self, db: Session):
        self._db = db

    def por_identidad(self, sub: str) -> int | None:
        return self._db.execute(text("SELECT id FROM paciente WHERE keycloak_sub = :sub"),
                                {"sub": sub}).scalar()

    def por_correo(self, correo_normalizado: str) -> int | None:
        return self._db.execute(text("SELECT id FROM paciente WHERE correo = :c"),
                                {"c": correo_normalizado}).scalar()

    def registrar(self, sub: str, nombre: str, correo_normalizado: str) -> int:
        try:
            nuevo = self._db.execute(
                text("INSERT INTO paciente (nombre, keycloak_sub, correo) VALUES (:n, :s, :c) RETURNING id"),
                {"n": nombre, "s": sub, "c": correo_normalizado}).scalar()
            self._db.commit()
        except IntegrityError as e:
            self._db.rollback()
            nombre_constraint = getattr(getattr(getattr(e, "orig", None), "diag", None), "constraint_name", None)
            if nombre_constraint == "uq_paciente_correo":
                raise ConflictoCorreoPaciente() from None
            raise
        except Exception:
            self._db.rollback()
            raise
        return nuevo


class RepositorioTurnosSql:
    def __init__(self, db: Session):
        self._db = db

    def existe_medico(self, medico_id: int) -> bool:
        return self._db.execute(text("SELECT 1 FROM medico WHERE id = :id"), {"id": medico_id}).first() is not None

    def buscar_horario(self, medico_id: int, inicio: datetime) -> Horario | None:
        fila = self._db.execute(
            text("SELECT id, medico_id, inicio FROM horario_agenda WHERE medico_id = :m AND inicio = :i"),
            {"m": medico_id, "i": inicio}).first()
        return Horario(id=fila[0], medico_id=fila[1], inicio=fila[2]) if fila else None

    def buscar_turno_activo_de_horario(self, horario_id: int) -> Turno | None:
        fila = self._db.execute(
            text(f"SELECT {_COLUMNAS_TURNO} WHERE t.horario_id = :h AND t.estado = 'activo'"),
            {"h": horario_id}).first()
        return _turno(fila) if fila else None

    def buscar_clave(self, paciente_id: int, clave: str) -> ClaveReserva | None:
        fila = self._db.execute(
            text("SELECT paciente_id, clave, huella_peticion, turno_id FROM idempotencia_reserva "
                 "WHERE paciente_id = :p AND clave = :c"), {"p": paciente_id, "c": clave}).first()
        return ClaveReserva(paciente_id=fila[0], clave=fila[1], huella=fila[2].strip(), turno_id=fila[3]) \
            if fila else None

    def obtener_turno(self, turno_id: int) -> Turno:
        fila = self._db.execute(text(f"SELECT {_COLUMNAS_TURNO} WHERE t.id = :id"), {"id": turno_id}).first()
        if fila is None:
            raise LookupError(f"turno {turno_id} no existe")
        return _turno(fila)

    def crear_turno_con_clave(self, horario: Horario, paciente_id: int, clave: str | None,
                              huella: str | None) -> Turno:
        try:
            turno_id = self._db.execute(
                text("INSERT INTO turno (horario_id, medico_id, paciente_id, estado) "
                     "VALUES (:h, :m, :p, 'activo') RETURNING id"),
                {"h": horario.id, "m": horario.medico_id, "p": paciente_id}).scalar()
            if clave is not None:
                self._db.execute(
                    text("INSERT INTO idempotencia_reserva (paciente_id, clave, huella_peticion, turno_id) "
                         "VALUES (:p, :c, :hu, :t)"), {"p": paciente_id, "c": clave, "hu": huella, "t": turno_id})
            self._db.commit()
        except IntegrityError as e:
            self._db.rollback()
            nombre = getattr(getattr(getattr(e, "orig", None), "diag", None), "constraint_name", None)
            if nombre == "uq_turno_horario_activo":
                raise ConflictoSlotActivo() from e
            if nombre == "pk_idempotencia_reserva":
                raise ConflictoClaveIdempotencia() from e
            raise
        except Exception:
            self._db.rollback()
            raise
        return Turno(id=turno_id, horario_id=horario.id, medico_id=horario.medico_id, paciente_id=paciente_id,
                     inicio=horario.inicio, estado="activo")

    def registrar_clave(self, paciente_id: int, clave: str, huella: str, turno_id: int) -> bool:
        fila = self._db.execute(
            text("INSERT INTO idempotencia_reserva (paciente_id, clave, huella_peticion, turno_id) "
                 "VALUES (:p, :c, :h, :t) ON CONFLICT (paciente_id, clave) DO NOTHING RETURNING turno_id"),
            {"p": paciente_id, "c": clave, "h": huella, "t": turno_id}).first()
        self._db.commit()
        return fila is not None
