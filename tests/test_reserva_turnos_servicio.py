from datetime import datetime, timedelta, timezone

import pytest

from app.aplicacion.reserva_turnos import ReservarTurno
from app.dominio.errores_turnos import (HorarioNoExiste, HorarioOcupado, HorarioPasado, IdempotenciaReutilizada,
                                        MedicoNoExiste, PacienteNoExiste)
from tests.falsos_turnos import PacientesFalso, RelojFijo, TurnosFalso

UTC = timezone.utc
AHORA = datetime(2030, 1, 1, 9, 0, tzinfo=UTC)
SLOT = datetime(2030, 1, 1, 10, 0, tzinfo=UTC)


def armar(slot=SLOT):
    turnos = TurnosFalso()
    h = turnos.agregar_horario(1, slot)
    pacientes = PacientesFalso(yo=10, otro=20)
    return ReservarTurno(turnos, pacientes, RelojFijo(AHORA)), turnos, h


def test_ac01_reserva_crea_turno_activo():
    uc, _, _ = armar()
    r = uc.reservar("yo", 1, SLOT)
    assert r.creado and r.turno.estado == "activo" and r.turno.paciente_id == 10


def test_ac01_con_clave_nueva():
    uc, t, _ = armar()
    assert uc.reservar("yo", 1, SLOT, "k1").creado
    assert (10, "k1") in t.claves


def test_ac02_horario_ocupado_por_otro():
    uc, t, h = armar()
    t.agregar_turno(h, 20)
    with pytest.raises(HorarioOcupado):
        uc.reservar("yo", 1, SLOT)
    assert len(t.turnos) == 1


def test_ac02_carrera_otro_paciente_devuelve_horario_ocupado():
    uc, t, h = armar()
    t.conflicto_slot = True
    t.ganador = t.agregar_turno(h, 20)
    t.turnos.pop(t.ganador.id)
    with pytest.raises(HorarioOcupado):
        uc.reservar("yo", 1, SLOT)


def test_ac03_pasado():
    uc, t, _ = armar(datetime(2029, 1, 1, 10, 0, tzinfo=UTC))
    with pytest.raises(HorarioPasado):
        uc.reservar("yo", 1, datetime(2029, 1, 1, 10, 0, tzinfo=UTC))
    assert not t.turnos


def test_ac09_inicio_igual_a_ahora():
    uc, _, _ = armar(AHORA)
    with pytest.raises(HorarioPasado):
        uc.reservar("yo", 1, AHORA)


def test_ac05_otro_medico_misma_hora():
    uc, t, h = armar()
    t.agregar_turno(h, 20)
    t.agregar_horario(2, SLOT)
    assert uc.reservar("yo", 2, SLOT).creado


def test_ac06_medico_no_existe():
    uc, _, _ = armar()
    with pytest.raises(MedicoNoExiste):
        uc.reservar("yo", 99, SLOT)


def test_ac07_paciente_no_existe():
    uc, _, _ = armar()
    with pytest.raises(PacienteNoExiste):
        uc.reservar("nadie", 1, SLOT)


def test_ac11_slot_no_existe_y_microsegundos():
    uc, _, _ = armar()
    with pytest.raises(HorarioNoExiste):
        uc.reservar("yo", 1, SLOT + timedelta(microseconds=1))
    with pytest.raises(HorarioNoExiste):
        uc.reservar("yo", 1, SLOT + timedelta(minutes=7))


def test_ac12_misma_clave_misma_huella_devuelve_turno_existente():
    uc, t, _ = armar()
    r1 = uc.reservar("yo", 1, SLOT, "k")
    r2 = uc.reservar("yo", 1, SLOT, "k")
    assert not r2.creado and r2.turno.id == r1.turno.id and len(t.turnos) == 1


def test_ac12_huella_igual_con_otro_desfase():
    uc, _, _ = armar()
    r1 = uc.reservar("yo", 1, SLOT, "k")
    otro = SLOT.astimezone(timezone(timedelta(hours=-5)))
    assert uc.reservar("yo", 1, otro, "k").turno.id == r1.turno.id


def test_ac12_reintento_con_turno_cancelado_devuelve_estado_actual():
    uc, t, _ = armar()
    r1 = uc.reservar("yo", 1, SLOT, "k")
    from dataclasses import replace
    t.turnos[r1.turno.id] = replace(r1.turno, estado="cancelado")
    r2 = uc.reservar("yo", 1, SLOT, "k")
    assert r2.turno.estado == "cancelado" and not r2.creado


def test_ac12_carrera_mismo_paciente_devuelve_200():
    uc, t, h = armar()
    t.conflicto_slot = True
    t.ganador = t.agregar_turno(h, 10)
    t.turnos.pop(t.ganador.id)
    r = uc.reservar("yo", 1, SLOT, "k")
    assert not r.creado and r.turno.id == t.ganador.id


def test_ac13_misma_clave_otra_huella():
    uc, t, _ = armar()
    t.agregar_horario(1, SLOT + timedelta(minutes=30))
    uc.reservar("yo", 1, SLOT, "k")
    with pytest.raises(IdempotenciaReutilizada):
        uc.reservar("yo", 1, SLOT + timedelta(minutes=30), "k")


def test_ac13_registrar_clave_en_conflicto_con_otra_huella():
    uc, t, h = armar()
    turno = t.agregar_turno(h, 10)
    from app.dominio.turnos import ClaveReserva
    t.registrar_devuelve_false = True
    # la clave aparece "entre medias" con otra huella
    original = t.buscar_clave
    estado = {"n": 0}

    def buscar(p, c):
        estado["n"] += 1
        return None if estado["n"] == 1 else ClaveReserva(p, c, "otra", turno.id)

    t.buscar_clave = buscar
    with pytest.raises(IdempotenciaReutilizada):
        uc.reservar("yo", 1, SLOT, "k")


def test_ac14_turno_propio_sin_clave_devuelve_200():
    uc, t, h = armar()
    turno = t.agregar_turno(h, 10)
    r = uc.reservar("yo", 1, SLOT)
    assert not r.creado and r.turno.id == turno.id


def test_ac14_turno_propio_con_clave_nueva_la_registra():
    uc, t, h = armar()
    turno = t.agregar_turno(h, 10)
    r = uc.reservar("yo", 1, SLOT, "nueva")
    assert r.turno.id == turno.id and t.claves[(10, "nueva")].turno_id == turno.id


def test_ac14_turno_propio_con_inicio_pasado_devuelve_200():
    uc, t, h = armar(datetime(2020, 1, 1, tzinfo=UTC))
    t.agregar_turno(h, 10)
    assert not uc.reservar("yo", 1, datetime(2020, 1, 1, tzinfo=UTC)).creado


def test_ac17_slot_con_turno_cancelado_se_puede_reservar():
    uc, t, h = armar()
    t.agregar_turno(h, 20, "cancelado")
    assert uc.reservar("yo", 1, SLOT).creado


def test_ac12_clave_de_turno_cancelado_con_nuevo_activo_devuelve_el_cancelado():
    uc, t, h = armar()
    from app.dominio.turnos import ClaveReserva
    from app.aplicacion.reserva_turnos import calcular_huella
    cancelado = t.agregar_turno(h, 10, "cancelado")
    t.claves[(10, "K")] = ClaveReserva(10, "K", calcular_huella(1, SLOT), cancelado.id)
    t.agregar_turno(h, 10)
    r = uc.reservar("yo", 1, SLOT, "K")
    assert r.turno.id == cancelado.id


def test_r6_no_se_registra_clave_tras_error():
    uc, t, _ = armar()
    with pytest.raises(MedicoNoExiste):
        uc.reservar("yo", 99, SLOT, "k")
    assert not t.claves


def test_r8_precedencia_paciente_antes_que_medico():
    uc, _, _ = armar()
    with pytest.raises(PacienteNoExiste):
        uc.reservar("nadie", 99, SLOT)


def test_r8_precedencia_clave_antes_que_medico_y_pasado():
    uc, t, _ = armar()
    uc.reservar("yo", 1, SLOT, "k")
    with pytest.raises(IdempotenciaReutilizada):
        uc.reservar("yo", 99, SLOT, "k")


def test_r8_precedencia_medico_antes_que_slot():
    uc, _, _ = armar()
    with pytest.raises(MedicoNoExiste):
        uc.reservar("yo", 99, SLOT + timedelta(minutes=1))


def test_r8_precedencia_pasado_antes_que_ocupado():
    pasado = datetime(2020, 1, 1, tzinfo=UTC)
    uc, t, h = armar(pasado)
    t.agregar_turno(h, 20)
    with pytest.raises(HorarioPasado):
        uc.reservar("yo", 1, pasado)
