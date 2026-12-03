import os
import threading
from datetime import datetime, timezone

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="requiere PostgreSQL (DATABASE_URL)")

INICIO = datetime(2030, 1, 1, 10, 0, tzinfo=timezone.utc)


@pytest.fixture
def base():
    from sqlalchemy import text
    from app.adaptadores.persistencia.database import SessionLocal, crear_esquema
    from app.adaptadores.persistencia.esquema_turnos import crear_esquema_turnos
    crear_esquema()
    crear_esquema_turnos()
    crear_esquema_turnos()
    with SessionLocal() as db:
        db.execute(text("TRUNCATE idempotencia_reserva, turno, horario_agenda, paciente, medico "
                        "RESTART IDENTITY CASCADE"))
        db.execute(text("INSERT INTO medico (nombre) VALUES ('m')"))
        db.execute(text("INSERT INTO horario_agenda (medico_id, inicio) VALUES (1, :i)"), {"i": INICIO})
        for n in range(20):
            db.execute(text("INSERT INTO paciente (nombre, keycloak_sub) VALUES ('p', :s)"), {"s": f"sub{n}"})
        db.commit()
    return SessionLocal


def _concurrente(SessionLocal, n):
    from app.adaptadores.persistencia.repositorio_turnos import RepositorioPacientesSql, RepositorioTurnosSql
    from app.adaptadores.persistencia.reloj_sistema import RelojSistema
    from app.aplicacion.reserva_turnos import ReservarTurno
    from app.dominio.errores_turnos import HorarioOcupado
    resultados = []
    barrera = threading.Barrier(n)

    def hilo(i):
        with SessionLocal() as db:
            uc = ReservarTurno(RepositorioTurnosSql(db), RepositorioPacientesSql(db), RelojSistema())
            barrera.wait()
            try:
                resultados.append(201 if uc.reservar(f"sub{i}", 1, INICIO).creado else 200)
            except HorarioOcupado:
                resultados.append(409)

    hilos = [threading.Thread(target=hilo, args=(i,)) for i in range(n)]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    return resultados


@pytest.mark.parametrize("n", [2, 20])
def test_ac04_concurrencia(base, n):
    from sqlalchemy import text
    r = _concurrente(base, n)
    assert r.count(201) == 1 and r.count(409) == n - 1
    with base() as db:
        assert db.execute(text("SELECT count(*) FROM turno WHERE estado='activo'")).scalar() == 1
