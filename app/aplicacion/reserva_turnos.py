"""Caso de uso: reservar un turno."""
import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Protocol

from app.aplicacion.puertos_turnos import RelojPuerto, RepositorioPacientes, RepositorioTurnos
from app.dominio.errores_turnos import (ConflictoClaveIdempotencia, ConflictoSlotActivo, ErrorReserva,
                                        HorarioNoExiste, HorarioOcupado, IdempotenciaReutilizada,
                                        MedicoNoExiste, PacienteNoExiste)
from app.dominio.turnos import ResultadoReserva, Turno, verificar_no_pasado

log = logging.getLogger("app.reserva_turnos")


class GestionReservaTurnos(Protocol):
    def reservar(self, sub: str, medico_id: int, inicio: datetime,
                 clave: str | None = None) -> ResultadoReserva: ...


def calcular_huella(medico_id: int, inicio: datetime) -> str:
    utc = inicio.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    canonico = json.dumps({"medico_id": medico_id, "inicio": utc}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


class ReservarTurno:
    def __init__(self, turnos: RepositorioTurnos, pacientes: RepositorioPacientes, reloj: RelojPuerto):
        self._turnos = turnos
        self._pacientes = pacientes
        self._reloj = reloj

    def reservar(self, sub: str, medico_id: int, inicio: datetime, clave: str | None = None) -> ResultadoReserva:
        try:
            resultado = self._ejecutar(sub, medico_id, inicio, clave)
        except ErrorReserva as e:
            log.info("evento=reserva_rechazada code=%s status=%s medico_id=%s", e.codigo, e.estado_http,
                     medico_id)
            raise
        if resultado.creado:
            log.info("evento=reserva_creada status=201 medico_id=%s turno_id=%s", medico_id, resultado.turno.id)
        else:
            log.info("evento=reserva_devuelta status=200 medico_id=%s turno_id=%s", medico_id, resultado.turno.id)
        return resultado

    def _desde_clave(self, paciente_id: int, clave: str, huella: str) -> ResultadoReserva:
        existente = self._turnos.buscar_clave(paciente_id, clave)
        if existente is None:
            raise RuntimeError("clave de idempotencia no encontrada tras conflicto")
        if existente.huella != huella:
            raise IdempotenciaReutilizada()
        return ResultadoReserva(self._turnos.obtener_turno(existente.turno_id), False)

    def _turno_propio(self, paciente_id: int, turno: Turno, clave: str | None, huella: str) -> ResultadoReserva:
        if clave is not None and not self._turnos.registrar_clave(paciente_id, clave, huella, turno.id):
            return self._desde_clave(paciente_id, clave, huella)
        return ResultadoReserva(turno, False)

    def _ejecutar(self, sub: str, medico_id: int, inicio: datetime, clave: str | None) -> ResultadoReserva:
        paciente_id = self._pacientes.por_identidad(sub)
        if paciente_id is None:
            raise PacienteNoExiste()
        huella = calcular_huella(medico_id, inicio)
        if clave is not None and self._turnos.buscar_clave(paciente_id, clave) is not None:
            return self._desde_clave(paciente_id, clave, huella)
        if not self._turnos.existe_medico(medico_id):
            raise MedicoNoExiste()
        horario = self._turnos.buscar_horario(medico_id, inicio)
        if horario is None:
            raise HorarioNoExiste()
        activo = self._turnos.buscar_turno_activo_de_horario(horario.id)
        if activo is not None and activo.paciente_id == paciente_id:
            return self._turno_propio(paciente_id, activo, clave, huella)
        verificar_no_pasado(inicio, self._reloj.ahora())
        if activo is not None:
            raise HorarioOcupado()
        try:
            turno = self._turnos.crear_turno_con_clave(horario, paciente_id, clave, huella if clave else None)
        except ConflictoSlotActivo:
            ganador = self._turnos.buscar_turno_activo_de_horario(horario.id)
            if ganador is not None and ganador.paciente_id == paciente_id:
                return self._turno_propio(paciente_id, ganador, clave, huella)
            raise HorarioOcupado()
        except ConflictoClaveIdempotencia:
            return self._desde_clave(paciente_id, clave, huella)
        return ResultadoReserva(turno, True)
