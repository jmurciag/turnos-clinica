"""Creación idempotente del esquema de turnos."""
from pathlib import Path

from app.adaptadores.persistencia.database import DATABASE_SCHEMA, engine

ESQUEMA_TURNOS_SQL = Path(__file__).parent / "schema_turnos.sql"


def crear_esquema_turnos() -> None:
    sql = ESQUEMA_TURNOS_SQL.read_text(encoding="utf-8").replace('"__ESQUEMA__"', f'"{DATABASE_SCHEMA}"')
    sql = sql.replace("'__ESQUEMA__.", f"'{DATABASE_SCHEMA}.")
    conexion = engine.raw_connection()
    try:
        conexion.autocommit = False
        try:
            with conexion.cursor() as cursor:
                cursor.execute(sql)
            conexion.commit()
        except Exception:
            conexion.rollback()
            raise
    finally:
        conexion.close()
