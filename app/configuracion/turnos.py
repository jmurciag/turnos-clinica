"""Montaje de la extensión de turnos (configuración)."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.adaptadores.persistencia.database import SessionLocal
from app.adaptadores.persistencia.esquema_turnos import crear_esquema_turnos
from app.adaptadores.persistencia.reloj_sistema import RelojSistema
from app.adaptadores.persistencia.repositorio_turnos import RepositorioPacientesSql, RepositorioTurnosSql
from app.adaptadores.web.extensiones.turnos import obtener_gestion_reserva, router_turnos
from app.aplicacion.reserva_turnos import ReservarTurno


def _fabrica():
    db = SessionLocal()
    try:
        yield ReservarTurno(RepositorioTurnosSql(db), RepositorioPacientesSql(db), RelojSistema())
    finally:
        db.close()


def registrar_turnos(app: FastAPI) -> None:
    app.include_router(router_turnos)
    app.dependency_overrides[obtener_gestion_reserva] = _fabrica

    original = app.router.lifespan_context

    @asynccontextmanager
    async def ciclo(a):
        async with original(a) as estado:
            crear_esquema_turnos()
            yield estado

    app.router.lifespan_context = ciclo
