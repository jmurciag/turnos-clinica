# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
import os
from typing import Optional

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.dominio.usuario import Usuario

# Mismo modelo que Andamio: JWT de Keycloak, roles en realm_access.roles.
OIDC_ISSUER = os.environ.get("OIDC_ISSUER", "CHANGE_ME")

# auto_error=False: sin token, 401 (como Andamio), no el 403 por defecto de HTTPBearer.
_bearer = HTTPBearer(auto_error=False)
_jwks = jwt.PyJWKClient(f"{OIDC_ISSUER}/protocol/openid-connect/certs")


def usuario_actual(credenciales: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)) -> Usuario:
    if credenciales is None:
        raise HTTPException(status_code=401, headers={"WWW-Authenticate": "Bearer"})
    try:
        clave = _jwks.get_signing_key_from_jwt(credenciales.credentials)
        claims = jwt.decode(credenciales.credentials, clave.key, algorithms=["RS256"], issuer=OIDC_ISSUER,
                            options={"verify_aud": False})
    except jwt.PyJWTError:
        raise HTTPException(status_code=401)
    return Usuario(
        nombre=claims.get("preferred_username") or claims.get("sub", ""),
        roles=frozenset(claims.get("realm_access", {}).get("roles", [])),
        email=claims.get("email"),
    )


def requiere_roles(*roles: str):
    """Deja pasar si el usuario tiene alguno de los roles (deny-by-default, como PermissionEvaluator)."""

    def verificar(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
        if not usuario.roles.intersection(roles):
            raise HTTPException(status_code=403)
        return usuario

    return verificar
