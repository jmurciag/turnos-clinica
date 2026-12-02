# Generado por Andamio: no editar. Se reescribe con andamio-actualizar.sh (ver README).
"""
Lectura de la carga masiva como en Andamio (platform-files): CSV UTF-8 o XLSX (por la firma del archivo), la
primera fila es el encabezado y las filas sin valores no cuentan.
"""
import csv
import io

from app.dominio.errores import DatosInvalidos


def leer(contenido: bytes) -> list[dict[str, str]]:
    return _leer_xlsx(contenido) if contenido[:2] == b"PK" else _leer_csv(contenido)


def _leer_csv(contenido: bytes) -> list[dict[str, str]]:
    try:
        lector = csv.DictReader(io.StringIO(contenido.decode("utf-8")))
        return [dict(fila) for fila in lector if any((v or "").strip() for v in fila.values())]
    except (UnicodeDecodeError, csv.Error):
        raise DatosInvalidos("No fue posible leer el archivo CSV")


def _leer_xlsx(contenido: bytes) -> list[dict[str, str]]:
    try:
        from openpyxl import load_workbook

        hoja = load_workbook(io.BytesIO(contenido), read_only=True, data_only=False).worksheets[0]
        filas = list(hoja.iter_rows(values_only=True))
    except Exception:
        raise DatosInvalidos("No fue posible leer el archivo XLSX")
    if not filas:
        return []
    columnas = [_texto(c) for c in filas[0]]
    resultado = []
    for fila in filas[1:]:
        valores = {columnas[i]: _texto(v) for i, v in enumerate(fila) if i < len(columnas)}
        if any(v.strip() for v in valores.values()):
            resultado.append(valores)
    return resultado


def _texto(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)
