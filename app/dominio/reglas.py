# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""
Validación y conversión de lo que llega en un alta o modificación, con el mismo criterio y los mismos
mensajes que RuntimeDataService en Andamio. Las claves son el nombreColumna de cada campo.
"""
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.dominio.errores import DatosInvalidos


@dataclass(frozen=True)
class ReglasEntidad:
    tabla: str
    etiquetas: dict[str, str]  # todos los campos: columna -> nombre visible
    tipos: dict[str, str]  # columna -> tipo de Andamio (STRING, DECIMAL, ENUM...)
    requeridos: frozenset[str] = frozenset()
    opciones: dict[str, list[str]] = field(default_factory=dict)
    relaciones: dict[str, str] = field(default_factory=dict)  # columna -> tabla referenciada

    def etiqueta(self, columna: str) -> str:
        return self.etiquetas.get(columna, columna)

    def es(self, columna: str, *tipos: str) -> bool:
        return self.tipos.get(columna) in tipos


def validar(reglas: ReglasEntidad, datos: dict, es_alta: bool) -> dict:
    """Los valores ya convertidos al tipo de cada columna; DatosInvalidos con el mensaje de Andamio si algo no va."""
    if not isinstance(datos, dict):
        raise DatosInvalidos("El cuerpo tiene que ser un objeto JSON")
    valores = {}
    for columna, valor in datos.items():
        if columna not in reglas.etiquetas:
            raise DatosInvalidos(f"Campo desconocido: {columna}")
        etiqueta = reglas.etiqueta(columna)
        if reglas.es(columna, "COMPUTED"):
            raise DatosInvalidos(f"El campo '{etiqueta}' es calculado: lo llena la base")
        if reglas.es(columna, "FILE") and valor is not None:
            raise DatosInvalidos(f"El campo '{etiqueta}' es un archivo: se sube con POST .../{{id}}/archivos/{columna} "
                                 "(por acá solo se puede quitar, con null)")
        if valor is None:
            if columna in reglas.requeridos:
                raise DatosInvalidos(f"El campo '{etiqueta}' es requerido")
            valores[columna] = None
            continue
        valores[columna] = convertir(reglas, columna, valor)
    if es_alta:
        for requerido in reglas.requeridos:
            if requerido not in datos:
                raise DatosInvalidos(f"El campo '{reglas.etiqueta(requerido)}' es requerido")
    return valores


def reconvertir(reglas: ReglasEntidad, datos: dict) -> dict:
    """Lo que devolvió un hook (JSON) vuelve a los tipos de cada columna; las claves desconocidas se descartan."""
    return {columna: (None if valor is None else convertir(reglas, columna, valor))
            for columna, valor in datos.items()
            if columna in reglas.etiquetas and not reglas.es(columna, "COMPUTED", "FILE")}


def convertir(reglas: ReglasEntidad, columna: str, valor):
    etiqueta, tipo = reglas.etiqueta(columna), reglas.tipos[columna]
    texto = valor.strip() if isinstance(valor, str) else str(valor)
    try:
        if tipo in ("STRING", "TEXT"):
            return valor if isinstance(valor, str) else texto
        if tipo in ("INTEGER", "RELATION"):
            if isinstance(valor, bool):
                raise ValueError
            return int(valor) if isinstance(valor, int) else int(texto)
        if tipo == "DECIMAL":
            return Decimal(texto)
        if tipo == "BOOLEAN":
            return valor if isinstance(valor, bool) else texto.lower() == "true"
        if tipo == "DATE":
            return date.fromisoformat(texto)
        if tipo == "DATETIME":
            return datetime.fromisoformat(texto.replace("Z", "+00:00"))
        if tipo == "JSON":
            if isinstance(valor, str):
                try:
                    return json.loads(valor)
                except ValueError:
                    raise DatosInvalidos(f"El campo '{etiqueta}' espera un JSON válido y recibió '{valor}'")
            return valor
        if tipo == "ENUM":
            opciones = reglas.opciones.get(columna, [])
            if texto not in opciones:
                raise DatosInvalidos(f"El campo '{etiqueta}' acepta [{', '.join(opciones)}] y recibió '{texto}'")
            return texto
    except (ValueError, InvalidOperation):
        raise DatosInvalidos(f"El campo '{etiqueta}' espera un valor {tipo} y recibió '{texto}'")
    return valor


def datos_de_fila(reglas: ReglasEntidad, fila: dict[str, str]) -> dict:
    """Una fila de carga masiva como datos de un alta: el encabezado puede ser el nombreColumna o la etiqueta."""
    datos = {}
    for columna, etiqueta in reglas.etiquetas.items():
        if reglas.es(columna, "COMPUTED", "FILE"):
            continue
        valor = fila[columna] if columna in fila else fila.get(etiqueta)
        if valor is not None and str(valor).strip():
            datos[columna] = str(valor).strip()
    return datos
