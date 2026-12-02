# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""Repositorio de una entidad sobre SQLAlchemy: implementa app.aplicacion.puertos.Repositorio."""
import re
from typing import Optional

from sqlalchemy import false, or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dominio.errores import Conflicto


def asignar(fila, valores: dict) -> None:
    """Asigna por nombre de columna (el atributo del modelo puede llamarse distinto, p. ej. una palabra reservada)."""
    for columna, valor in valores.items():
        setattr(fila, fila.__mapper__.get_property_by_column(fila.__table__.c[columna]).key, valor)


def registro(fila) -> dict:
    """El registro como lo devuelve Andamio: id, campos y estado_workflow (sin creado_en)."""
    return {c.name: getattr(fila, fila.__mapper__.get_property_by_column(c).key)
            for c in fila.__table__.columns if c.name != "creado_en"}


class RepositorioSql:
    """Comparte la sesión con los demás adaptadores de la misma petición: cada escritura confirma todo lo pendiente."""

    def __init__(self, db: Session, modelo, tabla: str):
        self.db = db
        self.modelo = modelo
        self.tabla = tabla

    def listar(self, pagina: int, tamano: int, buscar: Optional[str], buscables: tuple[str, ...],
               orden: Optional[tuple[str, bool]]) -> tuple[list[dict], int]:
        consulta = self.db.query(self.modelo)
        if buscar:
            consulta = consulta.filter(self._busqueda(buscar, buscables))
        total = consulta.count()
        criterio = []
        if orden is not None:
            columna = self.modelo.__table__.c[orden[0]]
            criterio.append(columna.desc() if orden[1] else columna.asc())
        filas = consulta.order_by(*criterio, self.modelo.id).offset(pagina * tamano).limit(tamano).all()
        return [registro(f) for f in filas], total

    def _busqueda(self, texto: str, buscables: tuple[str, ...]):
        """?buscar= como en Andamio: el texto aparece (sin distinguir mayúsculas, literal) en algún campo de texto u
        opción, o es el id del registro."""
        patron = "%" + texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        condiciones = [self.modelo.__table__.c[columna].ilike(patron, escape="\\") for columna in buscables]
        if re.fullmatch(r"\d{1,18}", texto):
            condiciones.append(self.modelo.id == int(texto))
        return or_(false(), *condiciones)

    def buscar(self, id: int) -> Optional[dict]:
        fila = self.db.get(self.modelo, id)
        return None if fila is None else registro(fila)

    def crear(self, valores: dict) -> dict:
        fila = self.modelo()
        asignar(fila, valores)
        self.db.add(fila)
        self._confirmar()
        self.db.refresh(fila)
        return registro(fila)

    def actualizar(self, id: int, valores: dict) -> dict:
        fila = self.db.get(self.modelo, id)
        asignar(fila, valores)
        self._confirmar()
        self.db.refresh(fila)
        return registro(fila)

    def eliminar(self, id: int) -> None:
        self.db.delete(self.db.get(self.modelo, id))
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflicto(f"No se puede eliminar el registro {id} de {self.tabla}: otros registros lo referencian")

    def existe_otro(self, columna: str, valor, id: Optional[int]) -> bool:
        return self.db.execute(text(f'SELECT id FROM "{self.tabla}" WHERE "{columna}" = :valor AND id <> :id LIMIT 1'),
                               {"valor": valor, "id": id or -1}).first() is not None

    def existe_en(self, tabla: str, id: int) -> bool:
        return bool(self.db.execute(text(f'SELECT EXISTS (SELECT 1 FROM "{tabla}" WHERE id = :id)'), {"id": id}).scalar())

    def deshacer(self) -> None:
        self.db.rollback()

    def _confirmar(self) -> None:
        """Un UNIQUE o FOREIGN KEY que la validación no alcanzó a ver (p. ej. una carrera) es Conflicto."""
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflicto("La operación viola una restricción de los datos (valor repetido o referencia inexistente)")
