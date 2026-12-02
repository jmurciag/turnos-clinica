# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""Paginado y orden con el mismo contrato que el runtime de Andamio: ?pagina=&tamano=, 20 por defecto, 200 máximo."""
from typing import Optional

from app.dominio.errores import DatosInvalidos

TAMANO_DEFECTO = 20
TAMANO_MAXIMO = 200


def pagina_y_tamano(pagina: Optional[int], tamano: Optional[int]) -> tuple[int, int]:
    p = 0 if pagina is None or pagina < 0 else pagina
    t = TAMANO_DEFECTO if tamano is None or tamano <= 0 else min(tamano, TAMANO_MAXIMO)
    return p, t


def criterio_de_orden(orden: Optional[str], ordenables: tuple[str, ...]) -> Optional[tuple[str, bool]]:
    """?orden=columna o columna,desc: (columna, descendente); el id siempre desempata."""
    if not orden or not orden.strip():
        return None
    columna, _, direccion = (parte.strip() for parte in orden.strip().partition(","))
    if direccion and direccion.lower() not in ("asc", "desc"):
        raise DatosInvalidos(f"La dirección del orden es asc o desc, no '{direccion}'")
    if columna not in ordenables:
        raise DatosInvalidos(f"No se puede ordenar por '{columna}'")
    return columna, direccion.lower() == "desc"


def pagina_de(filas: list[dict], pagina: int, tamano: int, total: int) -> dict:
    return {"contenido": filas, "pagina": pagina, "tamano": tamano, "totalElementos": total}
