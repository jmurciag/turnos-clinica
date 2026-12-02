# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""
Errores del negocio. No saben de HTTP: el adaptador web los traduce a ProblemDetail con el mismo estado y
mensaje que Andamio (DatosInvalidos 400, AccesoDenegado 403, NoEncontrado 404, Conflicto 409).
"""


class ErrorDominio(Exception):
    def __init__(self, mensaje: str):
        super().__init__(mensaje)
        self.mensaje = mensaje


class DatosInvalidos(ErrorDominio):
    """Lo que llegó no cumple las reglas de los campos."""


class AccesoDenegado(ErrorDominio):
    """Una regla del negocio (p. ej. del workflow) no deja hacer la operación a este usuario."""


class NoEncontrado(ErrorDominio):
    """El registro (o el campo) no existe."""


class Conflicto(ErrorDominio):
    """La operación choca con el estado de los datos: un valor repetido, una referencia, un hook que la veta."""


def no_encontrado(id: int, tabla: str) -> NoEncontrado:
    return NoEncontrado(f"Registro {id} no encontrado en {tabla}")
