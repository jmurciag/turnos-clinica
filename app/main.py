# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""Punto de entrada: arma la aplicación FastAPI con los adaptadores web y la configuración."""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.adaptadores.persistencia.database import crear_esquema
from app.adaptadores.web import errores
from app.adaptadores.web.seguridad import usuario_actual
from app.configuracion import dependencias

# uvicorn no configura el logger raíz: sin esto no se ven los log.info de la app.
logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    crear_esquema()  # schema.sql: crea lo que falte; sobre la base de Andamio no cambia nada.
    yield


app = FastAPI(title="Turnos Clínica (exportada de Andamio)", lifespan=ciclo_de_vida)
errores.registrar(app)

# Orígenes del frontend generado, separados por coma.
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGENES", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Content-Disposition"],
)


@app.get("/salud")
def salud():
    """Público (sin token): el health check del balanceador o del orquestador."""
    return {"estado": "ok"}


# Primero las extensiones (editables): sus rutas propias ganan sobre /{id} de las generadas.
from app.configuracion.turnos import registrar_turnos
registrar_turnos(app)
