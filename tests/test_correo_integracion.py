import os

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="requiere PostgreSQL (DATABASE_URL)")


@pytest.fixture
def base():
    from sqlalchemy import text
    from app.adaptadores.persistencia import migracion_correo
    from app.adaptadores.persistencia.database import SessionLocal, crear_esquema, engine
    from app.adaptadores.persistencia.esquema_turnos import crear_esquema_turnos
    crear_esquema()
    crear_esquema_turnos()
    with SessionLocal() as db:
        db.execute(text("DROP INDEX IF EXISTS uq_paciente_correo"))
        db.execute(text("TRUNCATE idempotencia_reserva, turno, horario_agenda, paciente, medico "
                        "RESTART IDENTITY CASCADE"))
        db.commit()
    return SessionLocal, migracion_correo


def _migrar(mod):
    assert mod.migrar() == 0


def test_ac01_ac07_registro_en_postgres(base):
    from sqlalchemy import text
    from app.adaptadores.persistencia.repositorio_turnos import RepositorioPacientesSql
    from app.aplicacion.registro_paciente import RegistrarPaciente
    SessionLocal, mod = base
    _migrar(mod)
    with SessionLocal() as db:
        uc = RegistrarPaciente(RepositorioPacientesSql(db))
        a = uc.registrar("s1", "Ana", "ana@mail.com")
        assert uc.registrar("s2", "Ana", "Ana@Mail.com") == a
        assert uc.buscar("ANA@MAIL.COM") == a  # ac02
        b = uc.registrar("s3", "Ana2", "ana2@mail.com")
        assert b != a
        assert db.execute(text("SELECT count(*) FROM paciente")).scalar() == 2


def test_ac04_insert_directo_rechazado(base):
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError
    SessionLocal, mod = base
    _migrar(mod)
    with SessionLocal() as db:
        db.execute(text("INSERT INTO paciente (nombre, keycloak_sub, correo) VALUES ('a','s1','ana@mail.com')"))
        db.commit()
        with pytest.raises(IntegrityError):
            db.execute(text("INSERT INTO paciente (nombre, keycloak_sub, correo) "
                            "VALUES ('a','s2','ana@mail.com')"))
            db.commit()
        db.rollback()


def test_ac06_duplicados_no_borran_ni_crean_indice(base, capsys):
    from sqlalchemy import text
    SessionLocal, mod = base
    with SessionLocal() as db:
        db.execute(text("INSERT INTO paciente (nombre, keycloak_sub, correo) VALUES ('a','s1','ana@mail.com')"))
        db.execute(text("INSERT INTO paciente (nombre, keycloak_sub, correo) VALUES ('a','s2','Ana@Mail.com')"))
        db.commit()
    assert mod.migrar() != 0
    with SessionLocal() as db:
        assert db.execute(text("SELECT count(*) FROM paciente")).scalar() == 2
        assert db.execute(text("SELECT count(*) FROM pg_class WHERE relname='uq_paciente_correo'")).scalar() == 0


def test_ac06_consolidar_y_migrar(base):
    from sqlalchemy import text
    from app.adaptadores.persistencia import consolidar_pacientes
    SessionLocal, mod = base
    with SessionLocal() as db:
        db.execute(text("INSERT INTO paciente (nombre, keycloak_sub, correo) VALUES ('a','s1','ana@mail.com')"))
        db.execute(text("INSERT INTO paciente (nombre, keycloak_sub, correo) VALUES ('a','s2','Ana@Mail.com')"))
        db.commit()
    assert consolidar_pacientes.consolidar() == 0
    _migrar(mod)
    _migrar(mod)  # idempotente
    with SessionLocal() as db:
        assert db.execute(text("SELECT count(*) FROM paciente")).scalar() == 1
