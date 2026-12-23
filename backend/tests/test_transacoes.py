from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import auth, models
from app.crud_helpers import get_or_create_skill
from app.database import engine, tipo_integridade


CADASTRO = {
    "nome": "Aluno Teste", "email": "aluno@example.com",
    "password": "senha-ficticia", "role": "student",
}


def _registrar(client, **dados):
    resposta = client.post("/auth/register", json={**CADASTRO, **dados})
    assert resposta.status_code == 201
    return {"Authorization": "Bearer " + resposta.json()["access_token"]}


def test_cadastro_duplicado_no_flush_e_reuso_da_sessao(client, db_session):
    _registrar(client)
    resposta = client.post("/auth/register", json={**CADASTRO, "role": "company"})
    assert resposta.status_code == 400
    assert resposta.json() == {"detail": "E-mail já cadastrado."}
    assert db_session.query(models.User).count() == 1
    assert db_session.query(models.CompanyProfile).count() == 0
    _registrar(client, role="company", email="empresa@example.com")
    assert db_session.query(models.CompanyProfile).count() == 1


def test_falha_ao_gravar_perfil_desfaz_usuario(client, db_session, caplog):
    db_session.execute(text("""
        CREATE TRIGGER impedir_perfil BEFORE INSERT ON student_profiles
        BEGIN SELECT RAISE(ABORT, 'detalhe-interno-ficticio'); END
    """))
    resposta = client.post("/auth/register", json=CADASTRO)
    assert resposta.status_code == 500
    assert resposta.json() == {"detail": "Não foi possível concluir a operação."}
    assert "detalhe-interno-ficticio" not in caplog.text
    assert db_session.query(models.User).count() == 0
    assert db_session.query(models.StudentProfile).count() == 0


def test_conexoes_fiscalizam_fk_e_rollback_desfaz_savepoint(db_session):
    for bind in (engine, db_session.get_bind()):
        with bind.connect() as primeira, bind.connect() as segunda:
            for conn in (primeira, segunda):
                assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1

    skill = get_or_create_skill(db_session, "Competência fictícia")
    db_session.add(models.StudentSkill(student_id=999, skill_id=skill.id))
    with pytest.raises(IntegrityError) as erro:
        db_session.commit()
    assert tipo_integridade(erro.value) == "foreign_key"
    db_session.rollback()
    assert db_session.query(models.Skill).count() == 0


def test_candidatura_historico_favorito_e_autorizacao(client, db_session):
    aluno = _registrar(client)
    empresa = _registrar(client, role="company", email="empresa@example.com")
    vaga = models.Job(company_id=db_session.query(models.CompanyProfile).one().id, titulo="Teste")
    db_session.add(vaga)
    db_session.commit()
    url = f"/candidaturas/{vaga.id}"
    favorito = f"/favoritos/{vaga.id}"
    assert client.post(url, headers=empresa).status_code == 403
    assert client.post(url, headers=aluno).status_code == 201
    repetida = client.post(url, headers=aluno)
    assert repetida.status_code == 400
    assert repetida.json()["detail"] == "Você já se candidatou a esta vaga."
    assert db_session.query(models.Application).count() == 1
    assert db_session.query(models.ApplicationStatusHistory).count() == 1
    assert client.post(favorito, headers=aluno).status_code == 201
    assert client.post(favorito, headers=aluno).json()["mensagem"] == "Já estava favoritada."
    assert db_session.query(models.Favorite).count() == 1
    assert client.delete(f"/jobs/{vaga.id}", headers=empresa).status_code == 204
    assert db_session.query(models.Favorite).count() == 0
    assert db_session.query(models.ApplicationStatusHistory).count() == 0
    assert not db_session.execute(text("PRAGMA foreign_key_check")).all()


def test_fk_no_historico_nao_e_duplicidade_e_desfaz_candidatura(client, db_session):
    aluno = _registrar(client)
    _registrar(client, role="company", email="empresa@example.com")
    vaga = models.Job(company_id=db_session.query(models.CompanyProfile).one().id, titulo="Teste")
    db_session.add(vaga)
    db_session.commit()
    db_session.execute(text("""
        CREATE TRIGGER quebrar_vinculo AFTER INSERT ON application_status_history
        BEGIN UPDATE application_status_history SET application_id = -1 WHERE id = NEW.id; END
    """))
    resposta = client.post(f"/candidaturas/{vaga.id}", headers=aluno)
    assert resposta.status_code == 409
    assert resposta.json() == {"detail": "Conflito com um registro relacionado."}
    assert db_session.query(models.Application).count() == 0
    assert db_session.query(models.ApplicationStatusHistory).count() == 0


def test_recuperacao_com_falha_nao_enumera_contas(client, db_session, caplog):
    _registrar(client)
    db_session.execute(text("""
        CREATE TRIGGER impedir_token BEFORE INSERT ON password_reset_tokens
        BEGIN SELECT RAISE(ABORT, 'erro-token-ficticio'); END
    """))
    existente = client.post("/auth/esqueci-senha", json={"email": CADASTRO["email"]})
    ausente = client.post("/auth/esqueci-senha", json={"email": "ausente@example.com"})
    assert existente.status_code == ausente.status_code == 200
    assert existente.json() == ausente.json()
    assert existente.json()["token"] is None
    assert "erro-token-ficticio" not in caplog.text
    assert db_session.query(models.PasswordResetToken).count() == 0


def _solicitar_token(client, db):
    resposta = client.post("/auth/esqueci-senha", json={"email": CADASTRO["email"]})
    assert resposta.status_code == 200 and resposta.json()["token"] is None
    return db.query(models.PasswordResetToken).order_by(models.PasswordResetToken.id.desc()).first().token


def test_redefinicao_atomica_expiracao_e_invalidacao(client, db_session, caplog):
    _registrar(client)
    original = db_session.query(models.User).one().hashed_password
    expirado = _solicitar_token(client, db_session)
    db_session.query(models.PasswordResetToken).one().expira_em = datetime.utcnow() - timedelta(days=1)
    db_session.commit()
    anterior = _solicitar_token(client, db_session)
    atual = _solicitar_token(client, db_session)

    def redefinir(token):
        return client.post("/auth/redefinir-senha", json={"token": token, "nova_senha": "nova-ficticia"})

    assert redefinir(expirado).status_code == 400
    db_session.execute(text("""
        CREATE TRIGGER impedir_senha BEFORE UPDATE OF hashed_password ON users
        BEGIN SELECT RAISE(ABORT, 'erro-senha-ficticio'); END
    """))
    falha = redefinir(atual)
    assert falha.status_code == 500
    assert falha.json() == {"detail": "Não foi possível redefinir a senha."}
    assert db_session.query(models.User).one().hashed_password == original
    assert db_session.query(models.PasswordResetToken).filter_by(usado=True).count() == 0
    db_session.execute(text("DROP TRIGGER impedir_senha"))
    assert redefinir(atual).status_code == 200
    assert auth.verify_password("nova-ficticia", db_session.query(models.User).one().hashed_password)
    for token in (anterior, atual):
        assert redefinir(token).status_code == 400
        assert token not in caplog.text


def test_consumo_concorrente_nao_permite_segunda_troca(client, db_session, monkeypatch):
    _registrar(client)
    token = _solicitar_token(client, db_session)
    hash_original = auth.hash_password

    def consumir_em_outra_sessao(senha):
        # Intercala uma gravação real entre a consulta e a tentativa de consumo.
        with Session(db_session.get_bind()) as outra:
            outra.query(models.PasswordResetToken).filter_by(token=token).update({"usado": True})
            outra.query(models.User).one().hashed_password = hash_original("senha-vencedora")
            outra.commit()
        return hash_original(senha)

    monkeypatch.setattr(auth, "hash_password", consumir_em_outra_sessao)
    resposta = client.post("/auth/redefinir-senha", json={"token": token, "nova_senha": "segunda-senha"})
    assert resposta.status_code == 400
    assert auth.verify_password("senha-vencedora", db_session.query(models.User).one().hashed_password)
