import logging

from app.config import settings


def _registrar(client, email: str, role: str, nome: str, password: str = "senha123") -> str:
    r = client.post(
        "/auth/register",
        json={"email": email, "password": password, "role": role, "nome": nome},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_esqueci_senha_sem_demo_mode_nao_retorna_token(client, monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", False)
    _registrar(client, "alice@exemplo.com", "student", "Alice")

    r_existente = client.post("/auth/esqueci-senha", json={"email": "alice@exemplo.com"})
    r_inexistente = client.post("/auth/esqueci-senha", json={"email": "naoexiste@exemplo.com"})

    assert r_existente.status_code == 200
    assert r_inexistente.status_code == 200
    assert r_existente.json()["token"] is None
    assert r_inexistente.json()["token"] is None
    assert r_existente.json()["mensagem"] == r_inexistente.json()["mensagem"]


def test_esqueci_senha_com_demo_mode_retorna_token_e_loga_aviso(client, monkeypatch, caplog):
    monkeypatch.setattr(settings, "demo_mode", True)
    _registrar(client, "bob@exemplo.com", "student", "Bob")

    with caplog.at_level(logging.WARNING, logger="app.routers.auth_router"):
        r = client.post("/auth/esqueci-senha", json={"email": "bob@exemplo.com"})

    assert r.status_code == 200
    token = r.json()["token"]
    assert token is not None and len(token) > 10
    assert any("DEMO_MODE" in rec.getMessage() for rec in caplog.records)

    # Token continua funcionando na rota de redefinição
    r_reset = client.post(
        "/auth/redefinir-senha",
        json={"token": token, "nova_senha": "nova_senha_456"},
    )
    assert r_reset.status_code == 200

    # Não cadastrado continua sem token
    r_nao_existe = client.post("/auth/esqueci-senha", json={"email": "ninguem@exemplo.com"})
    assert r_nao_existe.status_code == 200
    assert r_nao_existe.json()["token"] is None


def test_get_students_removido_retorna_404(client):
    token_aluno = _registrar(client, "carol@exemplo.com", "student", "Carol")
    token_empresa = _registrar(client, "corp@exemplo.com", "company", "Corp")

    assert client.get("/students").status_code == 404
    assert client.get("/students", headers=_auth(token_aluno)).status_code == 404
    assert client.get("/students", headers=_auth(token_empresa)).status_code == 404

    # Rotas preservadas
    assert client.get("/students/me", headers=_auth(token_aluno)).status_code == 200
    assert client.get("/students/skills/all").status_code == 200
