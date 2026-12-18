"""Errores de la reserva de turnos y señales de conflicto de persistencia."""
from app.dominio.errores import ErrorDominio


class ErrorReserva(ErrorDominio):
    codigo = "ERROR_RESERVA"
    estado_http = 400

    def __init__(self, mensaje: str | None = None):
        super().__init__(mensaje or self.codigo)


class HorarioPasado(ErrorReserva):
    codigo = "HORARIO_PASADO"
    estado_http = 422


class HorarioOcupado(ErrorReserva):
    codigo = "HORARIO_OCUPADO"
    estado_http = 409


class MedicoNoExiste(ErrorReserva):
    codigo = "MEDICO_NO_EXISTE"
    estado_http = 404


class HorarioNoExiste(ErrorReserva):
    codigo = "HORARIO_NO_EXISTE"
    estado_http = 404


class PacienteNoExiste(ErrorReserva):
    codigo = "PACIENTE_NO_EXISTE"
    estado_http = 404


class IdempotenciaReutilizada(ErrorReserva):
    codigo = "CLAVE_IDEMPOTENCIA_REUTILIZADA"
    estado_http = 422


class ConflictoSlotActivo(Exception):
    """El slot ya tiene un turno activo (índice uq_turno_horario_activo)."""


class ConflictoCorreoPaciente(Exception):
    """El correo ya existe (índice uq_paciente_correo). Sin el correo en el mensaje."""


class ConflictoClaveIdempotencia(Exception):
    """La clave de idempotencia ya existe (pk_idempotencia_reserva)."""
