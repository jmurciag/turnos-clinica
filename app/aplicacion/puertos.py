# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""
Puertos de salida: lo que los casos de uso necesitan del mundo exterior. Los implementan los adaptadores
(app/adaptadores) y los conecta app/configuracion; los casos de uso no saben de SQL, HTTP ni SMTP.
"""
from typing import Optional, Protocol

from app.dominio.usuario import Usuario


class Repositorio(Protocol):
    """Los registros de una entidad, como diccionarios por nombreColumna (sin creado_en)."""

    def listar(self, pagina: int, tamano: int, buscar: Optional[str], buscables: tuple[str, ...],
               orden: Optional[tuple[str, bool]]) -> tuple[list[dict], int]: ...

    def buscar(self, id: int) -> Optional[dict]: ...

    def crear(self, valores: dict) -> dict: ...

    def actualizar(self, id: int, valores: dict) -> dict: ...

    def eliminar(self, id: int) -> None: ...

    def existe_otro(self, columna: str, valor, id: Optional[int]) -> bool: ...

    def existe_en(self, tabla: str, id: int) -> bool: ...

    def deshacer(self) -> None: ...


class EjecutorHooks(Protocol):
    """Los hooks de Andamio. ejecutar puede vetar (Conflicto); notificar nunca corta la operación."""

    def ejecutar(self, evento: str, datos: dict) -> dict: ...

    def notificar(self, evento: str, datos: dict) -> None: ...


class AlmacenamientoArchivos(Protocol):
    tamano_maximo: int

    def guardar(self, ruta: str, contenido: bytes) -> None: ...

    def leer(self, ruta: str) -> bytes: ...


class HistorialTransiciones(Protocol):
    def registrar(self, entidad: str, registro_id: int, desde: str, hacia: str, usuario: Usuario,
                  comentario: Optional[str]) -> None: ...

    def email_del_solicitante(self, entidad: str, registro_id: int, estado_inicial: str) -> Optional[str]: ...

    def listar(self, entidad: str, registro_id: int) -> list[dict]: ...


class Notificador(Protocol):
    def notificar(self, destinatario: str, plantilla: str, variables: dict[str, str]) -> None: ...
