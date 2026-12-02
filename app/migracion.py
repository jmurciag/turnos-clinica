# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""
Copia los datos de la app desde Andamio a la base de este proyecto (DATABASE_URL/DATABASE_SCHEMA). Se corre
una vez, sin levantar el servidor:

    python -m app.migracion --origen postgresql://usuario:clave@host:5432/andamio \\
        --archivos-endpoint http://minio:9000 --archivos-access-key ... --archivos-secret-key ...

Es idempotente: se puede repetir (p. ej. para traer lo que se cargó en Andamio después) sin duplicar nada.
Copia las filas con su id, las relaciones, el estado de workflow, el historial de transiciones (con el
email de quien envió cada registro, para las notificaciones) y el contenido de los archivos.
"""
import argparse
import json
import logging
import os
from dataclasses import dataclass

from psycopg2.extras import Json
from sqlalchemy import create_engine, make_url, text

from app.adaptadores.persistencia.database import DATABASE_SCHEMA, crear_esquema, engine

log = logging.getLogger("migracion")

APP_ID = 0


@dataclass(frozen=True)
class EntidadAMigrar:
    tabla: str
    id_en_andamio: int | None
    columnas: list[str]  # las que se copian (las calculadas las recalcula Postgres)
    relaciones: list[str]
    archivos: list[str]
    workflow: bool
    estado_inicial: str | None  # el del workflow: salir de él es "enviar" el registro


ENTIDADES = [

]


def _tabla(nombre: str) -> str:
    return f'"{DATABASE_SCHEMA}"."{nombre}"'


def _valor(valor):
    return Json(valor) if isinstance(valor, (dict, list)) else valor


def _columnas_en_origen(origen, esquema: str, entidad: EntidadAMigrar) -> list[str]:
    existentes = {fila[0] for fila in origen.execute(text(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = :e AND table_name = :t"),
        {"e": esquema, "t": entidad.tabla})}
    if not existentes:
        raise SystemExit(f"No existe la tabla {esquema}.{entidad.tabla} en Andamio")
    columnas = ["id", "creado_en"] + (["estado_workflow"] if entidad.workflow else []) + entidad.columnas
    return [c for c in columnas if c in existentes]


def migrar(url_origen, esquema_origen: str, plataforma: str, archivos_s3: dict | None) -> None:
    crear_esquema()
    origen_engine = create_engine(url_origen)
    with origen_engine.connect() as origen, engine.begin() as destino:
        # Primero todas las filas sin relaciones (pueden apuntar a cualquier tabla); después las relaciones.
        for entidad in ENTIDADES:
            columnas = [c for c in _columnas_en_origen(origen, esquema_origen, entidad) if c not in entidad.relaciones]
            lista = ", ".join(f'"{c}"' for c in columnas)
            marcadores = ", ".join(f":{c}" for c in columnas)
            copiadas = 0
            for fila in origen.execute(text(f'SELECT {lista} FROM "{esquema_origen}"."{entidad.tabla}" ORDER BY id')).mappings():
                copiadas += destino.execute(text(
                    f"INSERT INTO {_tabla(entidad.tabla)} ({lista}) VALUES ({marcadores}) ON CONFLICT (id) DO NOTHING"),
                    {c: _valor(fila[c]) for c in columnas}).rowcount
            log.info("Migración: %s filas nuevas en %s", copiadas, entidad.tabla)
        for entidad in ENTIDADES:
            existentes = _columnas_en_origen(origen, esquema_origen, entidad)
            for columna in [r for r in entidad.relaciones if r in existentes]:
                for fila in origen.execute(text(f'SELECT id, "{columna}" AS valor FROM "{esquema_origen}"."{entidad.tabla}" '
                                                f'WHERE "{columna}" IS NOT NULL')).mappings():
                    destino.execute(text(f'UPDATE {_tabla(entidad.tabla)} SET "{columna}" = :valor WHERE id = :id'),
                                    {"valor": fila["valor"], "id": fila["id"]})
            destino.execute(text(f"SELECT setval(pg_get_serial_sequence(:t, 'id'), "
                                 f"GREATEST((SELECT COALESCE(MAX(id), 0) FROM {_tabla(entidad.tabla)}), 1))"),
                            {"t": _tabla(entidad.tabla)})
        for entidad in ENTIDADES:
            if entidad.workflow and entidad.id_en_andamio is not None:
                _copiar_historial(origen, destino, plataforma, entidad)
        if archivos_s3:
            _copiar_archivos(destino, archivos_s3)
        elif any(entidad.archivos for entidad in ENTIDADES):
            log.warning("Migración: sin --archivos-endpoint, el contenido de los archivos no se copia")
    log.info("Migración desde Andamio terminada")


def _copiar_historial(origen, destino, plataforma: str, entidad: EntidadAMigrar) -> None:
    """El historial de Andamio identifica cada registro como <app>:<entidad>:<fila>."""
    prefijo = f"{APP_ID}:{entidad.id_en_andamio}:"
    emails = {f["solicitud_id"]: f["email"] for f in origen.execute(text(
        f'SELECT solicitud_id, email FROM "{plataforma}".workflow_envio WHERE solicitud_id LIKE :p'),
        {"p": prefijo + "%"}).mappings()}
    copiadas = 0
    for t in origen.execute(text(
            f'SELECT solicitud_id, estado_desde, estado_hacia, usuario, comentario, fecha FROM "{plataforma}".transicion_estado '
            "WHERE solicitud_id LIKE :p ORDER BY fecha, id"), {"p": prefijo + "%"}).mappings():
        registro_id = int(t["solicitud_id"][len(prefijo):])
        copiadas += destino.execute(text(
            f"INSERT INTO {_tabla('transicion_workflow')} (entidad, registro_id, estado_desde, estado_hacia, usuario, "
            "email, comentario, fecha) SELECT :entidad, :registro, :desde, :hacia, :usuario, :email, :comentario, :fecha "
            f"WHERE NOT EXISTS (SELECT 1 FROM {_tabla('transicion_workflow')} WHERE entidad = :entidad "
            "AND registro_id = :registro AND estado_hacia = :hacia AND fecha = :fecha)"),
            {"entidad": entidad.tabla, "registro": registro_id, "desde": t["estado_desde"], "hacia": t["estado_hacia"],
             "usuario": t["usuario"], "comentario": t["comentario"], "fecha": t["fecha"],
             "email": emails.get(t["solicitud_id"]) if t["estado_desde"] == entidad.estado_inicial else None}).rowcount
    log.info("Migración: %s transiciones nuevas en el historial de %s", copiadas, entidad.tabla)


def _copiar_archivos(destino, s3: dict) -> None:
    pass


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    # Cada opción puede venir también del entorno (MIGRACION_ANDAMIO_*), p. ej. en una tarea de la
    # infraestructura con las claves desde un gestor de secretos.
    entorno = os.environ.get
    argumentos = argparse.ArgumentParser(description="Migra los datos de la app desde Andamio.")
    argumentos.add_argument("--origen", default=entorno("MIGRACION_ANDAMIO_URL"),
                            help="URL de la base de Andamio (postgresql://usuario@host/andamio)")
    argumentos.add_argument("--origen-clave", default=entorno("MIGRACION_ANDAMIO_CLAVE"),
                            help="clave de la base de Andamio, si no va en la URL")
    argumentos.add_argument("--esquema-origen", default=entorno("MIGRACION_ANDAMIO_ESQUEMA", "CHANGE_ME"),
                            help="esquema de la app en Andamio")
    argumentos.add_argument("--esquema-plataforma", default=entorno("MIGRACION_ANDAMIO_ESQUEMA_PLATAFORMA", "public"),
                            help="esquema de las tablas fijas de Andamio")
    argumentos.add_argument("--archivos-endpoint", default=entorno("MIGRACION_ANDAMIO_ARCHIVOS_ENDPOINT", ""),
                            help="MinIO/S3 de Andamio, para copiar los archivos")
    argumentos.add_argument("--archivos-region", default=entorno("MIGRACION_ANDAMIO_ARCHIVOS_REGION", "us-east-1"))
    argumentos.add_argument("--archivos-access-key", default=entorno("MIGRACION_ANDAMIO_ARCHIVOS_ACCESS_KEY", ""))
    argumentos.add_argument("--archivos-secret-key", default=entorno("MIGRACION_ANDAMIO_ARCHIVOS_SECRET_KEY", ""))
    a = argumentos.parse_args()
    if not a.origen:
        argumentos.error("falta --origen (o MIGRACION_ANDAMIO_URL)")
    origen = make_url(a.origen)
    if a.origen_clave:
        origen = origen.set(password=a.origen_clave)
    s3 = None
    if a.archivos_endpoint:
        s3 = {"endpoint": a.archivos_endpoint, "region": a.archivos_region,
              "access_key": a.archivos_access_key, "secret_key": a.archivos_secret_key}
    migrar(origen, a.esquema_origen, a.esquema_plataforma, s3)


if __name__ == "__main__":
    main()
