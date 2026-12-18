"""Normalización del correo: única fuente de verdad para comparar y persistir."""
import unicodedata


def normalizar_correo(correo: str) -> str:
    return unicodedata.normalize("NFKC", correo).strip().casefold()
