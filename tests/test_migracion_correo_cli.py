import subprocess
import sys


def test_ac06_cli_exige_confirmar_respaldo():
    r = subprocess.run([sys.executable, "-m", "app.adaptadores.persistencia.migracion_correo"],
                       capture_output=True, text=True)
    assert r.returncode != 0 and "confirmar-respaldo" in r.stderr
