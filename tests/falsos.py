# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""Implementaciones en memoria de los puertos de salida, para probar los casos de uso sin base, HTTP ni SMTP."""
from typing import Optional


class RepositorioEnMemoria:
    def __init__(self):
        self.filas: dict[int, dict] = {}
        self.repetidos: set[str] = set()  # columnas en las que existe_otro responde que sí
        self.relaciones_inexistentes = False
        self.deshechos = 0

    def listar(self, pagina, tamano, buscar, buscables, orden):
        filas = sorted(self.filas.values(), key=lambda f: f["id"])
        return [dict(f) for f in filas[pagina * tamano:(pagina + 1) * tamano]], len(filas)

    def buscar(self, id: int) -> Optional[dict]:
        fila = self.filas.get(id)
        return None if fila is None else dict(fila)

    def crear(self, valores: dict) -> dict:
        id = max(self.filas, default=0) + 1
        self.filas[id] = {"id": id, **valores}
        return dict(self.filas[id])

    def actualizar(self, id: int, valores: dict) -> dict:
        self.filas[id].update(valores)
        return dict(self.filas[id])

    def eliminar(self, id: int) -> None:
        del self.filas[id]

    def existe_otro(self, columna: str, valor, id) -> bool:
        return columna in self.repetidos

    def existe_en(self, tabla: str, id: int) -> bool:
        return not self.relaciones_inexistentes

    def deshacer(self) -> None:
        self.deshechos += 1


class HooksSinEfecto:
    def __init__(self):
        self.eventos: list[str] = []

    def ejecutar(self, evento: str, datos: dict) -> dict:
        self.eventos.append(evento)
        return datos

    def notificar(self, evento: str, datos: dict) -> None:
        self.eventos.append(evento)


class ArchivosEnMemoria:
    tamano_maximo = 10 * 1024 * 1024

    def __init__(self):
        self.contenidos: dict[str, bytes] = {}

    def guardar(self, ruta: str, contenido: bytes) -> None:
        self.contenidos[ruta] = contenido

    def leer(self, ruta: str) -> bytes:
        return self.contenidos[ruta]


class HistorialEnMemoria:
    def __init__(self):
        self.transiciones: list[dict] = []

    def registrar(self, entidad, registro_id, desde, hacia, usuario, comentario) -> None:
        self.transiciones.append({"entidad": entidad, "registro_id": registro_id, "desde": desde, "hacia": hacia,
                                  "usuario": usuario.nombre, "email": usuario.email, "comentario": comentario,
                                  "fecha": None})

    def email_del_solicitante(self, entidad, registro_id, estado_inicial) -> Optional[str]:
        envios = [t for t in self.transiciones if t["registro_id"] == registro_id and t["desde"] == estado_inicial]
        return envios[-1]["email"] if envios else None

    def listar(self, entidad, registro_id) -> list[dict]:
        return [t for t in self.transiciones if t["registro_id"] == registro_id]


class NotificadorEnMemoria:
    def __init__(self):
        self.enviados: list[tuple[str, str, dict]] = []

    def notificar(self, destinatario: str, plantilla: str, variables: dict[str, str]) -> None:
        self.enviados.append((destinatario, plantilla, variables))
