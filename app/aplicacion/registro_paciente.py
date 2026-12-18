"""Caso de uso: registrar un paciente de forma idempotente por correo normalizado."""
import logging
from typing import Protocol

from app.aplicacion.puertos_turnos import RepositorioPacientes
from app.dominio.correo import normalizar_correo
from app.dominio.errores_turnos import ConflictoCorreoPaciente

log = logging.getLogger("app.registro_paciente")


class GestionRegistroPaciente(Protocol):
    def registrar(self, sub: str, nombre: str, correo: str) -> int: ...

    def buscar(self, correo: str) -> int | None: ...


class RegistrarPaciente:
    def __init__(self, pacientes: RepositorioPacientes):
        self._pacientes = pacientes

    def buscar(self, correo: str) -> int | None:
        return self._pacientes.por_correo(normalizar_correo(correo))

    def registrar(self, sub: str, nombre: str, correo: str) -> int:
        normalizado = normalizar_correo(correo)
        existente = self._pacientes.por_correo(normalizado)
        if existente is not None:
            log.info("evento=paciente_correo_existente paciente_id=%s", existente)
            return existente
        try:
            nuevo = self._pacientes.registrar(sub, nombre, normalizado)
        except ConflictoCorreoPaciente:
            ganador = self._pacientes.por_correo(normalizado)
            if ganador is None:
                raise
            log.info("evento=paciente_correo_carrera paciente_id=%s", ganador)
            return ganador
        log.info("evento=paciente_registrado paciente_id=%s", nuevo)
        return nuevo
