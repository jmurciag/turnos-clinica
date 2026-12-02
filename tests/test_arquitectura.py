# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""
Reglas de arquitectura del proyecto (hexagonal): dependencias hacia el dominio, dominio y aplicación sin
frameworks, adaptadores que no se conocen entre sí, la web solo por los puertos de entrada y puertos como
protocolos. Si una falla, se corrige el código, no esta prueba (Andamio Cuadrilla la protege).
"""
import ast
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"
FRAMEWORKS = {"fastapi", "starlette", "sqlalchemy", "pydantic", "jwt", "psycopg2", "quickjs", "boto3", "botocore",
              "openpyxl", "uvicorn", "multipart", "httpx", "smtplib"}
# Los puntos de entrada arman la aplicación: pueden usar cualquier capa.
ENTRADAS = {"app.main", "app.migracion"}


def _nombre(ruta: Path) -> str:
    partes = ruta.relative_to(APP.parent).with_suffix("").parts
    return ".".join(partes[:-1] if partes[-1] == "__init__" else partes)


MODULOS = {ruta: _nombre(ruta) for ruta in APP.rglob("*.py")}
CONOCIDOS = set(MODULOS.values())


def _en(modulo: str, paquete: str) -> bool:
    return modulo == paquete or modulo.startswith(paquete + ".")


def _importaciones(ruta: Path) -> list[tuple[str, tuple[str, ...]]]:
    """(módulo importado, nombres importados de él) de cada import, con los relativos resueltos."""
    modulo = MODULOS[ruta]
    paquete = modulo if ruta.name == "__init__.py" else modulo.rpartition(".")[0]
    resultado = []
    for nodo in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            resultado.extend((alias.name, ()) for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            base = nodo.module or ""
            if nodo.level:
                partes = paquete.split(".")[:len(paquete.split(".")) - (nodo.level - 1)]
                base = ".".join(partes + ([base] if base else []))
            for alias in nodo.names:
                submodulo = f"{base}.{alias.name}"
                resultado.append((submodulo, ()) if submodulo in CONOCIDOS else (base, (alias.name,)))
    return resultado


def _violaciones(capa: str, prohibido) -> list[str]:
    encontradas = []
    for ruta, modulo in MODULOS.items():
        if _en(modulo, capa):
            for importado, nombres in _importaciones(ruta):
                motivo = prohibido(modulo, importado, nombres)
                if motivo:
                    encontradas.append(f"{modulo} importa {importado}: {motivo}")
    return encontradas


def _adaptador(modulo: str) -> str:
    """El adaptador al que pertenece un módulo: app.adaptadores.<nombre>."""
    return ".".join(modulo.split(".")[:3])


class ArquitecturaTest(unittest.TestCase):

    def test_el_dominio_no_depende_de_frameworks_ni_de_otras_capas(self):
        def prohibido(modulo, importado, nombres):
            if importado.split(".")[0] in FRAMEWORKS:
                return "el dominio no usa frameworks"
            if _en(importado, "app") and not _en(importado, "app.dominio"):
                return "el dominio no conoce las otras capas"
        self.assertEqual(_violaciones("app.dominio", prohibido), [])

    def test_la_aplicacion_solo_depende_del_dominio(self):
        def prohibido(modulo, importado, nombres):
            if importado.split(".")[0] in FRAMEWORKS:
                return "los casos de uso no usan frameworks: van por los puertos"
            if _en(importado, "app") and not (_en(importado, "app.dominio") or _en(importado, "app.aplicacion")):
                return "la aplicación no conoce adaptadores ni configuración"
        self.assertEqual(_violaciones("app.aplicacion", prohibido), [])

    def test_los_adaptadores_no_se_conocen_entre_si(self):
        def prohibido(modulo, importado, nombres):
            if not _en(importado, "app") or _en(importado, "app.dominio") or _en(importado, "app.aplicacion"):
                return None
            if _en(importado, "app.adaptadores") and _adaptador(importado) == _adaptador(modulo):
                return None
            return "un adaptador solo usa el dominio, los puertos y su propio paquete"
        self.assertEqual(_violaciones("app.adaptadores", prohibido), [])

    def test_la_web_entra_solo_por_los_puertos_de_entrada(self):
        def prohibido(modulo, importado, nombres):
            if _en(importado, "app.aplicacion") and (not nombres or not all(n.startswith("Gestion") for n in nombres)):
                return "la web usa los casos de uso solo por su puerto de entrada (Gestion...)"
        self.assertEqual(_violaciones("app.adaptadores.web", prohibido), [])

    def test_solo_los_puntos_de_entrada_y_la_configuracion_arman_la_aplicacion(self):
        def prohibido(modulo, importado, nombres):
            if (_en(importado, "app.configuracion") or importado in ENTRADAS) and modulo not in ENTRADAS \
                    and not (_en(modulo, "app.configuracion") and _en(importado, "app.configuracion")):
                return "solo app.main y app.migracion usan la configuración"
        for capa in ("app.dominio", "app.aplicacion", "app.adaptadores", "app.configuracion"):
            self.assertEqual(_violaciones(capa, prohibido), [], capa)

    def test_los_puertos_son_protocolos(self):
        sin_protocolo = []
        for ruta, modulo in MODULOS.items():
            if not _en(modulo, "app.aplicacion"):
                continue
            for nodo in ast.parse(ruta.read_text(encoding="utf-8")).body:
                es_puerto = modulo == "app.aplicacion.puertos" or nodo_nombre(nodo).startswith("Gestion")
                if isinstance(nodo, ast.ClassDef) and es_puerto:
                    bases = {b.id if isinstance(b, ast.Name) else getattr(b, "attr", "") for b in nodo.bases}
                    if "Protocol" not in bases:
                        sin_protocolo.append(f"{modulo}.{nodo.name}")
        self.assertEqual(sin_protocolo, [])


def nodo_nombre(nodo) -> str:
    return getattr(nodo, "name", "")
