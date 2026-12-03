import re
from pathlib import Path

TESTS = Path(__file__).parent
APP = TESTS.parent / "app"


def test_datetime_now_solo_en_reloj_sistema():
    for ruta in APP.rglob("*.py"):
        if ruta.name == "reloj_sistema.py":
            continue
        texto = ruta.read_text(encoding="utf-8")
        assert not re.search(r"datetime\.now\(|\.utcnow\(", texto), ruta


def test_cada_ac_de_la_spec_tiene_test():
    nombres = ""
    for ruta in TESTS.glob("test_*.py"):
        nombres += "\n".join(re.findall(r"def (test_\w+)", ruta.read_text(encoding="utf-8"))) + "\n"
    nombres = nombres.lower().replace("_", "")
    faltan = [f"AC-{n:02d}" for n in range(1, 18) if f"ac{n:02d}" not in nombres]
    # AC-04 solo se cubre en la integración con PostgreSQL
    assert faltan == [] or faltan == ["AC-04"], faltan
