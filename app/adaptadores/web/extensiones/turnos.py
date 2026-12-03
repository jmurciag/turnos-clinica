"""Extensión web: POST /turnos (reserva de turnos)."""
import logging
from datetime import timezone
from typing import Annotated, Callable, Optional

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from fastapi.security.utils import get_authorization_scheme_param
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt, field_validator

from app.adaptadores.web.errores import problema
from app.adaptadores.web.seguridad import usuario_actual
from app.aplicacion.reserva_turnos import GestionReservaTurnos
from app.dominio.errores_turnos import ErrorReserva
from app.dominio.turnos import ResultadoReserva, Turno
from app.dominio.usuario import Usuario

log = logging.getLogger("app.turnos.web")

ROL_PACIENTE = "PACIENTE"
MAX_INT64 = 2 ** 63 - 1


class IdentidadPaciente(BaseModel):
    sub: str


def _no_autorizado() -> HTTPException:
    return HTTPException(status_code=401, headers={"WWW-Authenticate": "Bearer"})


def leer_sub(token: str) -> str:
    """Lee el claim sub SIN verificar la firma: solo se llama tras usuario_actual sobre el mismo token."""
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
    except jwt.PyJWTError:
        raise _no_autorizado()
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise _no_autorizado()
    return sub


def paciente_autenticado(request: Request, usuario: Usuario = Depends(usuario_actual)) -> IdentidadPaciente:
    cabeceras = request.headers.getlist("authorization")
    if len(cabeceras) != 1:
        raise _no_autorizado()
    if ROL_PACIENTE not in usuario.roles:
        raise HTTPException(status_code=403)
    _, token = get_authorization_scheme_param(cabeceras[0])
    return IdentidadPaciente(sub=leer_sub(token))


def obtener_gestion_reserva() -> GestionReservaTurnos:
    """Placeholder: registrar_turnos lo sustituye por la fábrica real."""
    raise NotImplementedError("GestionReservaTurnos no está cableada")


class ReservaTurnoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medico_id: Annotated[StrictInt, Field(ge=1, le=MAX_INT64)]
    inicio: AwareDatetime

    @field_validator("inicio")
    @classmethod
    def _a_utc(cls, v):
        return v.astimezone(timezone.utc)


def _iso_z(dt) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _cuerpo_turno(turno: Turno) -> dict:
    return {"id": turno.id, "medico_id": turno.medico_id, "paciente_id": turno.paciente_id,
            "inicio": _iso_z(turno.inicio), "estado": turno.estado}


def _problema(status: int, detalle: Optional[str] = None, code: Optional[str] = None,
              headers: Optional[dict] = None) -> JSONResponse:
    respuesta = problema(status, detalle)
    if code is not None:
        import json
        cuerpo = json.loads(respuesta.body)
        cuerpo["code"] = code
        respuesta = JSONResponse(status_code=status, content=cuerpo, media_type="application/problem+json")
    if headers:
        respuesta.headers.update(headers)
    return respuesta


class RutaTurnos(APIRoute):
    def get_route_handler(self) -> Callable:
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            try:
                return await original(request)
            except ErrorReserva as e:
                return _problema(e.estado_http, e.mensaje if e.mensaje != e.codigo else None, code=e.codigo)
            except RequestValidationError as e:
                campos = ", ".join(sorted({".".join(str(p) for p in err["loc"]) for err in e.errors()}))
                log.info("evento=reserva_rechazada_borde status=422")
                return _problema(422, f"Entrada inválida en: {campos}")
            except HTTPException as e:
                log.info("evento=reserva_rechazada_borde status=%s", e.status_code)
                detalle = e.detail if isinstance(e.detail, str) and e.status_code not in (401, 403) else None
                return _problema(e.status_code, detalle, headers=e.headers)
            except Exception as e:
                log.error("evento=reserva_error_inesperado tipo=%s", type(e).__name__)
                return _problema(500)

        return handler


router_turnos = APIRouter(route_class=RutaTurnos)


@router_turnos.post("/turnos", status_code=201)
def reservar_turno(
    cuerpo: ReservaTurnoRequest,
    identidad: IdentidadPaciente = Depends(paciente_autenticado),
    gestion: GestionReservaTurnos = Depends(obtener_gestion_reserva),
    idempotency_key: Annotated[Optional[str], Header(min_length=1, max_length=128,
                                                     pattern=r"^[\x21-\x7E]+$")] = None,
):
    resultado: ResultadoReserva = gestion.reservar(identidad.sub, cuerpo.medico_id, cuerpo.inicio, idempotency_key)
    return JSONResponse(status_code=201 if resultado.creado else 200, content=_cuerpo_turno(resultado.turno))
