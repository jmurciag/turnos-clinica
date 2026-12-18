"""Consolida pacientes duplicados por correo normalizado: python -m app.adaptadores.persistencia.consolidar_pacientes

Conserva el paciente más antiguo (menor id), reasigna turno e idempotencia_reserva en una transacción por
grupo y borra el duplicado solo tras reasignar. Un conflicto de clave detiene el grupo sin cambios.
Reporta solo ids.
"""
import sys

from app.adaptadores.persistencia.database import engine
from app.adaptadores.persistencia.migracion_correo import _normalizar_existentes, grupos_duplicados


def consolidar(conexion=None, salida=sys.stderr) -> int:
    """Devuelve la cantidad de grupos que no se pudieron consolidar."""
    propia = conexion is None
    conexion = conexion or engine.raw_connection()
    fallidos = 0
    try:
        conexion.autocommit = False
        with conexion.cursor() as cur:
            _normalizar_existentes(cur)
        conexion.commit()
        with conexion.cursor() as cur:
            grupos = grupos_duplicados(cur)
        conexion.commit()
        for ids in grupos:
            conservado, duplicados = ids[0], ids[1:]
            try:
                with conexion.cursor() as cur:
                    for dup in duplicados:
                        cur.execute("SAVEPOINT g")
                        # La FK compuesta exige mover turno antes que idempotencia: se difiere moviendo ambos
                        # con la FK en el mismo UPDATE de turno primero.
                        cur.execute("SELECT count(*) FROM idempotencia_reserva d JOIN idempotencia_reserva c "
                                    "ON c.clave = d.clave AND c.paciente_id = %s WHERE d.paciente_id = %s",
                                    (conservado, dup))
                        if cur.fetchone()[0]:
                            raise ValueError("conflicto de clave de idempotencia")
                        cur.execute("ALTER TABLE idempotencia_reserva DROP CONSTRAINT fk_idempotencia_turno_paciente")
                        cur.execute("UPDATE turno SET paciente_id = %s WHERE paciente_id = %s", (conservado, dup))
                        cur.execute("UPDATE idempotencia_reserva SET paciente_id = %s WHERE paciente_id = %s",
                                    (conservado, dup))
                        cur.execute("ALTER TABLE idempotencia_reserva ADD CONSTRAINT fk_idempotencia_turno_paciente "
                                    "FOREIGN KEY (turno_id, paciente_id) REFERENCES turno(id, paciente_id)")
                        cur.execute("DELETE FROM paciente WHERE id = %s", (dup,))
                conexion.commit()
            except Exception as e:  # noqa: BLE001
                conexion.rollback()
                fallidos += 1
                print(f"ERROR: grupo no consolidado ({type(e).__name__}); ids: "
                      + ", ".join(str(x) for x in ids), file=salida)
        return fallidos
    finally:
        if propia:
            conexion.close()


if __name__ == "__main__":
    sys.exit(1 if consolidar() else 0)
