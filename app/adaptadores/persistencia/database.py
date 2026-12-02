# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
import os
import re
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base, sessionmaker


def _url_base():
    """DATABASE_URL, o sus partes (DATABASE_HOST, _PORT, _NAME, _USER, _PASSWORD): así la contraseña puede venir
    sola de un gestor de secretos, como en la infraestructura generada."""
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    if os.environ.get("DATABASE_HOST"):
        return URL.create("postgresql", username=os.environ.get("DATABASE_USER"),
                          password=os.environ.get("DATABASE_PASSWORD"), host=os.environ["DATABASE_HOST"],
                          port=int(os.environ.get("DATABASE_PORT", "5432")),
                          database=os.environ.get("DATABASE_NAME", "andamio"))
    return "postgresql://CHANGE_ME:CHANGE_ME@localhost:5432/andamio"


DATABASE_URL = _url_base()
# El esquema de Postgres de la app.
DATABASE_SCHEMA = os.environ.get("DATABASE_SCHEMA", "turnos_clinica")

if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", DATABASE_SCHEMA):
    raise ValueError(f"DATABASE_SCHEMA inválido: {DATABASE_SCHEMA!r}")

engine = create_engine(DATABASE_URL, connect_args={"options": f"-csearch_path={DATABASE_SCHEMA}"})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=engine)
Base = declarative_base()

ESQUEMA_SQL = Path(__file__).parent / "schema.sql"


def crear_esquema() -> None:
    """
    Corre schema.sql (el mismo DDL que crea Andamio al publicar): crea lo que falte, de forma aditiva.
    Sobre la base de Andamio no cambia nada.
    """
    sql = ESQUEMA_SQL.read_text(encoding="utf-8").replace('"__ESQUEMA__"', f'"{DATABASE_SCHEMA}"')
    # Con el cursor del driver y sin parámetros: así psycopg2 no interpreta los % del DDL (format() de
    # los bloques DO) como marcadores.
    conexion = engine.raw_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute(sql)
        conexion.commit()
    finally:
        conexion.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
