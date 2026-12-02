# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""Errores como ProblemDetail (RFC 9457), con los mismos estados y mensajes que Andamio."""
from http import HTTPStatus

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.dominio.errores import AccesoDenegado, Conflicto, DatosInvalidos, ErrorDominio, NoEncontrado

ESTADOS = {DatosInvalidos: 400, AccesoDenegado: 403, NoEncontrado: 404, Conflicto: 409}


def problema(status: int, detalle) -> JSONResponse:
    cuerpo = {"type": "about:blank", "title": HTTPStatus(status).phrase, "status": status}
    if detalle is not None:
        cuerpo["detail"] = detalle
    return JSONResponse(status_code=status, content=cuerpo, media_type="application/problem+json")


def registrar(app: FastAPI) -> None:
    @app.exception_handler(ErrorDominio)
    async def error_de_dominio(request: Request, exc: ErrorDominio):
        estado = next((s for clase, s in ESTADOS.items() if isinstance(exc, clase)), 400)
        return problema(estado, exc.mensaje)

    @app.exception_handler(HTTPException)
    async def error_http(request: Request, exc: HTTPException):
        respuesta = problema(exc.status_code, exc.detail if exc.detail != HTTPStatus(exc.status_code).phrase else None)
        respuesta.headers.update(exc.headers or {})
        return respuesta

    @app.exception_handler(RequestValidationError)
    async def error_de_entrada(request: Request, exc: RequestValidationError):
        # Un cuerpo que no es JSON, o un parámetro mal formado: 400 como en Andamio (FastAPI usaría 422).
        errores = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
        return problema(400, f"La solicitud es inválida: {errores}")
