import threading
from datetime import datetime, timezone

import pytest

from app.aplicacion.reserva_turnos import ReservarTurno
from app.dominio.errores_turnos import ConflictoSlotActivo, HorarioOcupado
from tests.falsos_turnos import PacientesFalso, RelojFijo, TurnosFalso

UTC = timezone.utc
SLOT = datetime(2030, 1, 1, 10, 0, tzinfo=UTC)


class TurnosConIndiceUnico(TurnosFalso):
    """Simula uq_turno_horario_activo: el INSERT es atómico y falla si ya hay un activo."""

    def __init__(self):
        super().__init__()
        self.cerrojo = threading.Lock()

    def crear_turno_con_clave(self, horario, paciente_id, clave, huella):
        with self.cerrojo:
            if any(t.horario_id == horario.id and t.estado == "activo" for t in self.turnos.values()):
                raise ConflictoSlotActivo()
            return super().crear_turno_con_clave(horario, paciente_id, clave, huella)


@pytest.mark.parametrize("n", [2, 20])
def test_ac04_concurrencia_un_solo_turno_activo(n):
    for _ in range(20):
        turnos = TurnosConIndiceUnico()
        turnos.agregar_horario(1, SLOT)
        pacientes = PacientesFalso(**{f"p{i}": i + 1 for i in range(n)})
        uc = ReservarTurno(turnos, pacientes, RelojFijo(datetime(2030, 1, 1, 9, tzinfo=UTC)))
        resultados = []
        barrera = threading.Barrier(n)

        def hilo(i):
            barrera.wait()
            try:
                uc.reservar(f"p{i}", 1, SLOT)
                resultados.append(201)
            except HorarioOcupado:
                resultados.append(409)

        hs = [threading.Thread(target=hilo, args=(i,)) for i in range(n)]
        [h.start() for h in hs]
        [h.join() for h in hs]
        assert resultados.count(201) == 1 and resultados.count(409) == n - 1
        assert sum(1 for t in turnos.turnos.values() if t.estado == "activo") == 1
