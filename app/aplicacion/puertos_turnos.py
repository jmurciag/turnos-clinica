"""Puertos de salida de la reserva de turnos."""
from datetime import datetime
from typing import Protocol

from app.dominio.turnos import ClaveReserva, Horario, Turno


class RelojPuerto(Protocol):
    def ahora(self) -> datetime: ...


class RepositorioPacientes(Protocol):
    def por_identidad(self, sub: str) -> int | None: ...


class RepositorioTurnos(Protocol):
    def existe_medico(self, medico_id: int) -> bool: ...

    def buscar_horario(self, medico_id: int, inicio: datetime) -> Horario | None: ...

    def buscar_turno_activo_de_horario(self, horario_id: int) -> Turno | None: ...

    def buscar_clave(self, paciente_id: int, clave: str) -> ClaveReserva | None: ...

    def obtener_turno(self, turno_id: int) -> Turno: ...

    def crear_turno_con_clave(self, horario: Horario, paciente_id: int, clave: str | None,
                              huella: str | None) -> Turno: ...

    def registrar_clave(self, paciente_id: int, clave: str, huella: str, turno_id: int) -> bool: ...
