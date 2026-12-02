# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
import pytest
from fastapi.testclient import TestClient

from app.adaptadores.web.seguridad import usuario_actual
from app.dominio.usuario import Usuario
from app.main import app


def como(*roles: str) -> None:
    """Las pruebas siguientes corren con un usuario con esos roles (sin Keycloak)."""
    app.dependency_overrides[usuario_actual] = lambda: Usuario(nombre="prueba", roles=frozenset(roles))


@pytest.fixture
def cliente():
    # Sin "with": no corre el ciclo de vida (schema.sql), así que no hace falta una base para estas pruebas.
    app.dependency_overrides.clear()
    yield TestClient(app)
    app.dependency_overrides.clear()
