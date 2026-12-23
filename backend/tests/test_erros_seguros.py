import logging

import pytest

from app import auth


def _sem_segredos(response, caplog, *segredos):
    for segredo in segredos:
        assert segredo not in response.text
        assert segredo not in caplog.text


def _validar_422(response, campo, tipo):
    assert response.status_code == 422
    erros = response.json()["detail"]
    assert any(e["loc"] == ["body", campo] and e["type"] == tipo for e in erros)
    for erro in erros:
        assert set(erro) == {"loc", "type", "msg"}
        assert isinstance(erro["msg"], str) and erro["msg"]


@pytest.mark.parametrize("dados,campo,tipo", [
    ({"password": "senha-ficticia"}, "email", "missing"),
    ({"nome": [{"credenciais": {"api_key": "chave-ficticia",
                                 "token": "token-ficticio"}}]}, "nome", "string_type"),
    ({"role": "credencial-ficticia"}, "role", "enum"),
])
def test_cadastro_invalido(client, caplog, dados, campo, tipo):
    caplog.set_level(logging.DEBUG)
    resposta = client.post("/auth/register", json=dados)
    _validar_422(resposta, campo, tipo)
    _sem_segredos(resposta, caplog, "senha-ficticia", "chave-ficticia",
                  "token-ficticio", "credencial-ficticia")


def test_json_truncado(client, caplog):
    caplog.set_level(logging.DEBUG)
    resposta = client.post(
        "/auth/register",
        content='{"password":"senha-ficticia",',
        headers={"Content-Type": "application/json"},
    )
    assert resposta.status_code == 422
    erro = resposta.json()["detail"][0]
    assert erro["type"] == "json_invalid"
    assert set(erro) == {"loc", "type", "msg"}
    _sem_segredos(resposta, caplog, "senha-ficticia")


def test_tokens_invalidos(client, caplog):
    caplog.set_level(logging.DEBUG)
    token = "token-invalido-ficticio"
    resposta = client.get("/students/me", headers={"Authorization": f"Bearer {token}"})
    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"
    _sem_segredos(resposta, caplog, token)

    for senha, status in [("abc12", 422), ("nova-senha-ficticia", 400)]:
        resposta = client.post("/auth/redefinir-senha", json={"token": token, "nova_senha": senha})
        assert resposta.status_code == status
        if status == 422:
            _validar_422(resposta, "nova_senha", "string_too_short")
        _sem_segredos(resposta, caplog, token, senha)


@pytest.mark.parametrize("role,url,campo,valor", [
    ("student", "/students/me", "disponibilidade", ["opcao-ficticia"]),
    ("company", "/candidaturas/1/1/status", "status", "opcao-ficticia"),
])
def test_value_error_serializavel_sem_refletir_valor(client, caplog, role, url, campo, valor):
    cadastro = client.post("/auth/register", json={
        "email": "teste@example.com", "nome": "Teste", "password": "senha-ficticia", "role": role,
    })
    token = cadastro.json()["access_token"]
    caplog.set_level(logging.DEBUG)
    resposta = client.put(url, json={campo: valor}, headers={"Authorization": f"Bearer {token}"})
    _validar_422(resposta, campo, "value_error")
    _sem_segredos(resposta, caplog, token, "opcao-ficticia", "ValueError")


def test_erro_interno_nao_registra_excecao_bruta(client, caplog, monkeypatch):
    def falhar(*args, **kwargs):
        raise RuntimeError("parametro-sql-ficticio")

    monkeypatch.setattr(auth.jwt, "decode", falhar)
    resposta = client.get("/students/me", headers={"Authorization": "Bearer token-ficticio"})
    assert resposta.status_code == 500
    assert resposta.json() == {"detail": "Erro interno do servidor."}
    assert "RuntimeError" in caplog.text
    _sem_segredos(resposta, caplog, "parametro-sql-ficticio", "token-ficticio")
