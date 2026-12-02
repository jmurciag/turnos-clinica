# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Usuario:
    """Quien hace la operación, con sus roles (los resuelve el adaptador de seguridad)."""

    nombre: str
    roles: frozenset[str]
    email: Optional[str] = None
