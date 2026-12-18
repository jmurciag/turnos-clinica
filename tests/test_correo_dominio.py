import pytest

from app.dominio.correo import normalizar_correo


def test_ac03_normaliza_espacios_y_mayusculas():
    assert normalizar_correo(" Ana@Mail.com ") == "ana@mail.com"


@pytest.mark.parametrize("valor", [" Ana@Mail.com ", "STRAßE@Mail.com", "ＡＮＡ@mail.com", "\tAna@Mail.com\n", "İ@x.com"])
def test_ac03_es_idempotente(valor):
    una = normalizar_correo(valor)
    assert normalizar_correo(una) == una


def test_ac03_casos_unicode():
    assert normalizar_correo("ＡＮＡ@mail.com") == "ana@mail.com"
    assert normalizar_correo("Straße@mail.com") == "strasse@mail.com"
