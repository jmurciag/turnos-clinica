"""Entidades y reglas de la reserva de turnos."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.dominio.errores_turnos import HorarioPasado

DURACION_TURNO = timedelta(minutes=30)


@dataclass(frozen=True)
class Horario:
    id: int
    medico_id: int
    inicio: datetime


@dataclass(frozen=True)
class Turno:
    id: int
    horario_id: int
    medico_id: int
    paciente_id: int
    inicio: datetime
    estado: str


@dataclass(frozen=True)
class ClaveReserva:
    paciente_id: int
    clave: str
    huella: str
    turno_id: int


@dataclass(frozen=True)
class ResultadoReserva:
    turno: Turno
    creado: bool


def verificar_no_pasado(inicio: datetime, ahora: datetime) -> None:
    if inicio.tzinfo is None or ahora.tzinfo is None:
        raise ValueError("Se requieren fechas con zona horaria")
    if inicio <= ahora:
        raise HorarioPasado()
