import time
from datetime import datetime, timezone

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.adaptadores.web import seguridad
from app.adaptadores.web.extensiones import turnos as ext
from app.dominio.turnos import ResultadoReserva, Turno
from app.main import app

INICIO = "2030-01-01T10:00:00Z"
CUERPO = {"medico_id": 1, "inicio": INICIO}
CLAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTRA = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class JwksPrueba:
    def get_signing_key_from_jwt(self, token):
        class K:
            key = CLAVE.public_key()
        return K()


class GestionEspia:
    def __init__(self):
        self.llamadas = []

    def reservar(self, sub, medico_id, inicio, clave=None):
        self.llamadas.append((sub, medico_id, inicio, clave))
        t = Turno(1, 1, medico_id, 10, inicio, "activo")
        return ResultadoReserva(t, True)


def token(sub="abc", roles=("PACIENTE",), clave=CLAVE, exp=None, **extra):
    claims = {"iss": seguridad.OIDC_ISSUER, "exp": exp or int(time.time()) + 600,
              "realm_access": {"roles": list(roles)}, **extra}
    if sub is not None:
        claims["sub"] = sub
    return jwt.encode(claims, clave, algorithm="RS256")


@pytest.fixture
def ctx(monkeypatch):
    app.dependency_overrides.clear()
    espia = GestionEspia()
    app.dependency_overrides[ext.obtener_gestion_reserva] = lambda: espia
    monkeypatch.setattr(seguridad, "_jwks", JwksPrueba())
    subs = []
    original = ext.leer_sub
    monkeypatch.setattr(ext, "leer_sub", lambda t: subs.append(t) or original(t))
    yield TestClient(app), espia, subs
    app.dependency_overrides.clear()


def auth(t):
    return {"Authorization": f"Bearer {t}"}


def test_ac15_sin_token_401_problem_json(ctx):
    c, espia, subs = ctx
    r = c.post("/turnos", json=CUERPO)
    assert r.status_code == 401 and r.headers["content-type"].startswith("application/problem+json")
    assert r.headers["www-authenticate"] == "Bearer"
    assert not subs and not espia.llamadas


def test_ac15_sin_token_y_cuerpo_invalido_401(ctx):
    c, _, _ = ctx
    assert c.post("/turnos", json={"x": 1}).status_code == 401


def test_ac15_firmado_con_otra_clave_401_sin_leer_sub(ctx):
    c, espia, subs = ctx
    r = c.post("/turnos", json=CUERPO, headers=auth(token(clave=OTRA)))
    assert r.status_code == 401 and not subs and not espia.llamadas


def test_ac15_firma_alterada_401(ctx):
    c, _, subs = ctx
    t = token()
    malo = t[:-4] + ("AAAA" if not t.endswith("AAAA") else "BBBB")
    assert c.post("/turnos", json=CUERPO, headers=auth(malo)).status_code == 401
    assert not subs


def test_ac15_token_caducado_401(ctx):
    c, _, subs = ctx
    assert c.post("/turnos", json=CUERPO, headers=auth(token(exp=int(time.time()) - 100))).status_code == 401
    assert not subs


def test_ac15_token_valido_sin_sub_401(ctx):
    c, _, _ = ctx
    for t in (token(sub=None), token(sub=""), token(sub=123)):
        assert c.post("/turnos", json=CUERPO, headers=auth(t)).status_code == 401


def test_ac15_dos_cabeceras_authorization_401(ctx):
    c, _, subs = ctx
    t = token()
    r = c.post("/turnos", json=CUERPO, headers=[("Authorization", f"Bearer {t}"), ("Authorization", f"Bearer {t}")])
    assert r.status_code == 401 and not subs


def test_ac15_ruta_completa_token_valido_llega_al_caso_de_uso_con_su_sub(ctx):
    c, espia, _ = ctx
    r = c.post("/turnos", json=CUERPO, headers={**auth(token(sub="sub-xyz")), "Idempotency-Key": "k1"})
    assert r.status_code == 201
    assert espia.llamadas[0][0] == "sub-xyz" and espia.llamadas[0][3] == "k1"
    assert r.json()["inicio"].endswith("Z")


def test_ac15_esquema_bearer_en_minusculas(ctx):
    c, espia, _ = ctx
    r = c.post("/turnos", json=CUERPO, headers={"Authorization": f"bearer {token(sub='s')}"})
    assert r.status_code == 201 and espia.llamadas[0][0] == "s"


def test_ac16_admin_403_sin_leer_sub(ctx):
    c, espia, subs = ctx
    r = c.post("/turnos", json=CUERPO, headers=auth(token(roles=("ANDAMIO_ADMIN",))))
    assert r.status_code == 403 and r.headers["content-type"].startswith("application/problem+json")
    assert not subs and not espia.llamadas


def test_ac16_admin_y_cuerpo_invalido_403(ctx):
    c, _, _ = ctx
    assert c.post("/turnos", json={}, headers=auth(token(roles=("ANDAMIO_ADMIN",)))).status_code == 403


def test_ac16_paciente_y_admin_puede_reservar(ctx):
    c, _, _ = ctx
    assert c.post("/turnos", json=CUERPO, headers=auth(token(roles=("PACIENTE", "ANDAMIO_ADMIN")))).status_code == 201


def test_ac08_json_malformado_sin_token_422(ctx):
    c, _, _ = ctx
    r = c.post("/turnos", content="{no", headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and r.headers["content-type"].startswith("application/problem+json")


def test_ac08_json_malformado_con_rol_no_paciente_422(ctx):
    c, _, _ = ctx
    h = {**auth(token(roles=("ANDAMIO_ADMIN",))), "Content-Type": "application/json"}
    assert c.post("/turnos", content="{no", headers=h).status_code == 422


def test_ac08_cuerpo_invalido_con_paciente_422(ctx):
    c, _, _ = ctx
    h = auth(token())
    assert c.post("/turnos", json={"medico_id": 1}, headers=h).status_code == 422
    assert c.post("/turnos", json={**CUERPO, "paciente_id": 5}, headers=h).status_code == 422
    assert c.post("/turnos", json={"medico_id": 1, "inicio": "2030-01-01T10:00:00"}, headers=h).status_code == 422
    for m in (0, 2 ** 63, True, 1.5, "1"):
        assert c.post("/turnos", json={"medico_id": m, "inicio": INICIO}, headers=h).status_code == 422
    for k in ("", "x" * 129, "a\x01b"):
        assert c.post("/turnos", json=CUERPO, headers={**h, "Idempotency-Key": k}).status_code == 422


def test_ac10_respuesta_normalizada_a_utc(ctx):
    c, espia, _ = ctx
    r = c.post("/turnos", json={"medico_id": 1, "inicio": "2030-01-01T05:00:00-05:00"}, headers=auth(token()))
    assert r.status_code == 201 and r.json()["inicio"] == INICIO


def test_error_inesperado_500_problem_json(ctx):
    c, espia, _ = ctx

    def falla(*a, **k):
        raise RuntimeError("boom")

    espia.reservar = falla
    r = c.post("/turnos", json=CUERPO, headers=auth(token()))
    assert r.status_code == 500 and r.headers["content-type"].startswith("application/problem+json")


def test_errores_de_reserva_con_code(ctx):
    from app.dominio.errores_turnos import HorarioOcupado
    c, espia, _ = ctx

    def falla(*a, **k):
        raise HorarioOcupado()

    espia.reservar = falla
    r = c.post("/turnos", json=CUERPO, headers=auth(token()))
    assert r.status_code == 409 and r.json()["code"] == "HORARIO_OCUPADO"


def test_regresion_endpoint_generado_sigue_400(ctx):
    c, _, _ = ctx
    schema = c.get("/openapi.json").json()
    assert "paciente_id" not in str(schema["components"]["schemas"]["ReservaTurnoRequest"]["properties"])
