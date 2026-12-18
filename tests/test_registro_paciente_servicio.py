import logging
import threading

import pytest

from app.aplicacion.registro_paciente import RegistrarPaciente
from app.dominio.errores_turnos import ConflictoCorreoPaciente
from tests.falsos_turnos import PacientesFalso


def test_ac01_segundo_registro_no_crea_paciente():
    pac = PacientesFalso()
    uc = RegistrarPaciente(pac)
    a = uc.registrar("s1", "Ana", "ana@mail.com")
    b = uc.registrar("s2", "Ana", "Ana@Mail.com")
    assert a == b
    assert len(pac.correos) == 1


def test_ac02_busqueda_con_mayusculas_devuelve_mismo_id():
    pac = PacientesFalso()
    uc = RegistrarPaciente(pac)
    pid = uc.registrar("s1", "Ana", "ana@mail.com")
    assert uc.buscar("ANA@MAIL.COM") == pid


def test_ac07_correos_distintos_son_pacientes_distintos():
    pac = PacientesFalso()
    uc = RegistrarPaciente(pac)
    a = uc.registrar("s1", "Ana", "ana@mail.com")
    b = uc.registrar("s2", "Ana2", "ana2@mail.com")
    assert a != b
    assert uc.buscar("ana@mail.com") == a
    assert uc.buscar("ana2@mail.com") == b


def test_ac05_carrera_relee_ganador():
    pac = PacientesFalso()
    uc = RegistrarPaciente(pac)
    ganador = pac.registrar("s0", "Ana", "ana@mail.com")
    pac.ocultar_correos = True  # la comprobación previa no ve al ganador: solo el conflicto lo revela
    assert uc.registrar("s1", "Ana", "Ana@Mail.com") == ganador


def test_ac05_veinte_hilos_un_solo_paciente():
    pac = PacientesFalso()
    variantes = ["ana@mail.com", "Ana@Mail.com", "ANA@MAIL.COM", " ana@MAIL.com "]
    ids, errores = [], []
    barrera = threading.Barrier(20)

    def hilo(i):
        barrera.wait()
        try:
            ids.append(RegistrarPaciente(pac).registrar(f"s{i}", "Ana", variantes[i % 4]))
        except Exception as e:  # noqa: BLE001
            errores.append(e)

    hilos = [threading.Thread(target=hilo, args=(i,)) for i in range(20)]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    assert errores == []
    assert len(set(ids)) == 1 and len(ids) == 20
    assert len(pac.correos) == 1


def test_ac01_logs_sin_correo(caplog):
    caplog.set_level(logging.DEBUG)
    pac = PacientesFalso()
    uc = RegistrarPaciente(pac)
    uc.registrar("s1", "Ana", "Ana@Mail.com")
    uc.registrar("s2", "Ana", "ana@mail.com")
    pac.ocultar_correos = True
    pac._conflicto_visto = False
    uc.registrar("s3", "Ana", "ANA@mail.com")
    assert caplog.records
    texto = caplog.text.lower()
    assert "ana@" not in texto and "mail.com" not in texto


def test_ac01_otro_constraint_se_relanza():
    class Falla(PacientesFalso):
        def registrar(self, sub, nombre, correo_normalizado):
            raise RuntimeError("keycloak_sub")

    with pytest.raises(RuntimeError):
        RegistrarPaciente(Falla()).registrar("s", "Ana", "ana@mail.com")


def test_ac01_conflicto_sin_ganador_se_propaga():
    class Siempre(PacientesFalso):
        def registrar(self, sub, nombre, correo_normalizado):
            raise ConflictoCorreoPaciente()

    with pytest.raises(ConflictoCorreoPaciente):
        RegistrarPaciente(Siempre()).registrar("s", "Ana", "ana@mail.com")
