"""Migración del correo de paciente: python -m app.adaptadores.persistencia.migracion_correo --confirmar-respaldo

Normaliza los correos existentes, detecta duplicados (reporta solo ids y conteos) y, si no hay,
crea el índice único con CONCURRENTLY. Sin CHECK: la normalización NFKC+casefold vive en el dominio
y no coincide con lower(btrim()) de PostgreSQL (ver README).
"""
import argparse
import sys

from app.adaptadores.persistencia.database import engine
from app.dominio.correo import normalizar_correo

LOTE = 500


def _normalizar_existentes(cur) -> None:
    cur.execute("SELECT id, correo FROM paciente WHERE correo IS NOT NULL ORDER BY id")
    filas = cur.fetchall()
    for i in range(0, len(filas), LOTE):
        for pid, correo in filas[i:i + LOTE]:
            nuevo = normalizar_correo(correo)
            if nuevo != correo:
                cur.execute("UPDATE paciente SET correo = %s WHERE id = %s", (nuevo, pid))


def grupos_duplicados(cur) -> list[list[int]]:
    cur.execute("SELECT array_agg(id ORDER BY id) FROM paciente WHERE correo IS NOT NULL "
                "GROUP BY correo HAVING count(*) > 1 ORDER BY min(id)")
    return [list(f[0]) for f in cur.fetchall()]


def _indice_invalido(cur) -> bool:
    cur.execute("SELECT i.indisvalid FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
                "WHERE c.relname = 'uq_paciente_correo' AND c.relnamespace = "
                "(SELECT oid FROM pg_namespace WHERE nspname = current_schema())")
    fila = cur.fetchone()
    return fila is not None and not fila[0]


def migrar(conexion=None, salida=sys.stderr) -> int:
    """Devuelve 0 si el índice quedó creado y válido, distinto de 0 en caso contrario."""
    propia = conexion is None
    conexion = conexion or engine.raw_connection()
    try:
        conexion.autocommit = True
        with conexion.cursor() as cur:
            _normalizar_existentes(cur)
            grupos = grupos_duplicados(cur)
            if grupos:
                print(f"ERROR: {len(grupos)} grupo(s) de pacientes con el mismo correo normalizado; "
                      "no se crea el índice. Consolidar y reintentar.", file=salida)
                for g in grupos:
                    print("  ids: " + ", ".join(str(x) for x in g), file=salida)
                return 2
            try:
                cur.execute("CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS uq_paciente_correo "
                            "ON paciente(correo)")
            except Exception as e:  # noqa: BLE001
                print(f"ERROR al crear el índice: {type(e).__name__}", file=salida)
                if _indice_invalido(cur):
                    cur.execute("DROP INDEX CONCURRENTLY IF EXISTS uq_paciente_correo")
                return 3
            if _indice_invalido(cur):
                cur.execute("DROP INDEX CONCURRENTLY IF EXISTS uq_paciente_correo")
                print("ERROR: el índice quedó inválido y se eliminó.", file=salida)
                return 3
        return 0
    finally:
        if propia:
            conexion.close()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirmar-respaldo", action="store_true", required=True,
                   help="confirma que se hizo pg_dump de la tabla paciente (la normalización es irreversible)")
    p.parse_args(argv)
    return migrar()


if __name__ == "__main__":
    sys.exit(main())
