"""Reloj del sistema: único uso de la hora actual."""
from datetime import datetime, timezone


class RelojSistema:
    def ahora(self) -> datetime:
        return datetime.now(timezone.utc)
