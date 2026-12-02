# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""
Conecta cada caso de uso con sus adaptadores, una vez por petición. Los adaptadores de persistencia comparten
la sesión de la petición: lo que registra el historial se confirma junto con el cambio de estado.
"""
from fastapi import Depends
from sqlalchemy.orm import Session

from app.adaptadores.persistencia.database import get_db
from app.adaptadores.persistencia.repositorio import RepositorioSql
