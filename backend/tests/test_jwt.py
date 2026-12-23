import secrets
import time

import jwt
import pytest

from app import auth, models
from app.config import settings


def test_token_emitido_e_autorizacao_pelo_banco(client, db_session):
    user = models.User(email="jwt@example.com", hashed_password="inativo", role=models.RoleEnum.student)
    db_session.add(user)
    db_session.commit()
    # A permissão deve vir do usuário atual, não de um papel antigo no JWT.
    token = auth.create_access_token({"sub": str(user.id), "role": "company"})
    claims = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    assert claims["sub"] == str(user.id)
    assert claims["exp"] > time.time()
    resposta = client.get("/candidaturas/empresa", headers={"Authorization": f"Bearer {token}"})
    assert resposta.status_code == 403


@pytest.mark.parametrize("caso", [
    "expirado", "sem_exp", "sem_sub", "sub_invalido", "sub_fora_da_faixa",
    "assinatura_invalida", "algoritmo_diferente",
])
def test_jwt_invalido_rejeitado_antes_da_consulta(client, db_session, monkeypatch, caso):
    claims = {"sub": "1", "role": "student", "exp": int(time.time()) + 300}
    if caso == "expirado":
        claims["exp"] = int(time.time()) - 60
    elif caso == "sem_exp":
        del claims["exp"]
    elif caso == "sem_sub":
        del claims["sub"]
    elif caso == "sub_invalido":
        claims["sub"] = "invalido"
    elif caso == "sub_fora_da_faixa":
        claims["sub"] = str(2**63)
    chave = secrets.token_hex(32) if caso == "assinatura_invalida" else settings.secret_key
    algoritmo = "HS512" if caso == "algoritmo_diferente" else "HS256"
    token = jwt.encode(claims, chave, algorithm=algoritmo)

    def consulta_inesperada(*args, **kwargs):
        pytest.fail("JWT inválido não deve chegar à consulta de usuário")

    monkeypatch.setattr(db_session, "get", consulta_inesperada)
    resposta = client.get("/students/me", headers={"Authorization": f"Bearer {token}"})
    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"
    assert token not in resposta.text
