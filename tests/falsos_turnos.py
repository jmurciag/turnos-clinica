"""Falsos en memoria para probar el caso de uso de reserva."""
import threading
from datetime import datetime, timezone

from app.dominio.errores_turnos import ConflictoClaveIdempotencia, ConflictoCorreoPaciente, ConflictoSlotActivo
from app.dominio.turnos import ClaveReserva, Horario, Turno


class RelojFijo:
    def __init__(self, ahora: datetime):
        self._ahora = ahora

    def ahora(self) -> datetime:
        return self._ahora


class PacientesFalso:
    def __init__(self, **subs: int):
        self.subs = subs
        self.correos: dict[str, int] = {}
        self.lock = threading.Lock()
        self._seq_pacientes = 1000
        # Simula la carrera: por_correo no ve al ganador hasta que registrar levanta el conflicto.
        self.ocultar_correos = False

    def por_identidad(self, sub):
        return self.subs.get(sub)

    def por_correo(self, correo_normalizado):
        if self.ocultar_correos and not getattr(self, "_conflicto_visto", False):
            return None
        return self.correos.get(correo_normalizado)

    def registrar(self, sub, nombre, correo_normalizado):
        with self.lock:
            if correo_normalizado in self.correos:
                self._conflicto_visto = True
                raise ConflictoCorreoPaciente()
            self._seq_pacientes += 1
            self.correos[correo_normalizado] = self._seq_pacientes
            self.subs[sub] = self._seq_pacientes
            return self._seq_pacientes


class TurnosFalso:
    def __init__(self):
        self.medicos: set[int] = set()
        self.horarios: dict[tuple[int, datetime], Horario] = {}
        self.turnos: dict[int, Turno] = {}
        self.claves: dict[tuple[int, str], ClaveReserva] = {}
        self._seq = 0
        self.conflicto_slot = False
        self.conflicto_clave = False
        self.registrar_devuelve_false = False
        self.inesperado: Exception | None = None
        self.ganador: Turno | None = None

    def agregar_horario(self, medico_id: int, inicio: datetime) -> Horario:
        self.medicos.add(medico_id)
        self._seq += 1
        h = Horario(self._seq, medico_id, inicio)
        self.horarios[(medico_id, inicio)] = h
        return h

    def agregar_turno(self, horario: Horario, paciente_id: int, estado="activo") -> Turno:
        self._seq += 1
        t = Turno(self._seq, horario.id, horario.medico_id, paciente_id, horario.inicio, estado)
        self.turnos[t.id] = t
        return t

    def existe_medico(self, medico_id):
        return medico_id in self.medicos

    def buscar_horario(self, medico_id, inicio):
        return self.horarios.get((medico_id, inicio))

    def buscar_turno_activo_de_horario(self, horario_id):
        for t in self.turnos.values():
            if t.horario_id == horario_id and t.estado == "activo":
                return t
        return None

    def buscar_clave(self, paciente_id, clave):
        return self.claves.get((paciente_id, clave))

    def obtener_turno(self, turno_id):
        return self.turnos[turno_id]

    def crear_turno_con_clave(self, horario, paciente_id, clave, huella):
        if self.inesperado:
            raise self.inesperado
        if self.conflicto_slot:
            if self.ganador is not None:
                self.turnos[self.ganador.id] = self.ganador
            raise ConflictoSlotActivo()
        if self.conflicto_clave:
            raise ConflictoClaveIdempotencia()
        t = self.agregar_turno(horario, paciente_id)
        if clave is not None:
            self.claves[(paciente_id, clave)] = ClaveReserva(paciente_id, clave, huella, t.id)
        return t

    def registrar_clave(self, paciente_id, clave, huella, turno_id):
        if self.registrar_devuelve_false:
            return False
        if (paciente_id, clave) in self.claves:
            return False
        self.claves[(paciente_id, clave)] = ClaveReserva(paciente_id, clave, huella, turno_id)
        return True


UTC = timezone.utc
