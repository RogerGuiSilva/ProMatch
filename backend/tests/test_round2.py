import json
import sys
from pathlib import Path
from unittest.mock import patch

from sqlalchemy.exc import IntegrityError

from app import ai_matching, models
from app.config import settings
from app.crud_helpers import get_or_create_skill
from app.routers import matching_router


def _registrar(client, email: str, role: str, nome: str, password: str = "senha123") -> str:
    r = client.post(
        "/auth/register",
        json={"email": email, "password": password, "role": role, "nome": nome},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_competencias_duplicadas_e_vazias_colapsam_em_uma_skill(client, db_session):
    token_aluno = _registrar(client, "dups.aluno@exemplo.com", "student", "Aluno Dups")
    token_empresa = _registrar(client, "dups.emp@exemplo.com", "company", "Empresa Dups")

    r_aluno = client.put(
        "/students/me",
        headers=_auth(token_aluno),
        json={"competencias": ["Python", "python", " PYTHON ", "   ", ""]},
    )
    assert r_aluno.status_code == 200, r_aluno.text
    assert r_aluno.json()["competencias"] == ["Python"]

    r_vaga = client.post(
        "/jobs",
        headers=_auth(token_empresa),
        json={
            "titulo": "Dev",
            "modalidade": "Remoto",
            "tipo_contratacao": "CLT",
            "competencias_requeridas": ["python", " PYTHON ", "Python", ""],
        },
    )
    assert r_vaga.status_code == 201, r_vaga.text
    job_id = r_vaga.json()["id"]
    assert r_vaga.json()["competencias_requeridas"] == ["Python"]

    r_upd = client.put(
        f"/jobs/{job_id}",
        headers=_auth(token_empresa),
        json={"competencias_requeridas": ["  PYTHON ", "python", "   "]},
    )
    assert r_upd.status_code == 200, r_upd.text
    assert r_upd.json()["competencias_requeridas"] == ["Python"]

    assert db_session.query(models.Skill).count() == 1


def test_get_or_create_skill_sem_curingas_like(db_session):
    s_pct = get_or_create_skill(db_session, "100%")
    s_num = get_or_create_skill(db_session, "1000")
    s_pct_2 = get_or_create_skill(db_session, "100%")
    assert s_pct.id != s_num.id
    assert s_pct.id == s_pct_2.id

    s_und = get_or_create_skill(db_session, "a_b")
    s_x = get_or_create_skill(db_session, "axb")
    s_und_2 = get_or_create_skill(db_session, "a_b")
    assert s_und.id != s_x.id
    assert s_und.id == s_und_2.id

    # Apenas % e _ isolados também não devem casar com outras skills
    s_only_pct = get_or_create_skill(db_session, "%")
    s_only_und = get_or_create_skill(db_session, "_")
    assert s_only_pct.id != s_pct.id
    assert s_only_und.id != s_und.id


def test_get_or_create_skill_trata_integrity_error_com_savepoint(db_session):
    existente = models.Skill(nome="Docker")
    db_session.add(existente)
    db_session.commit()

    # Simula corrida: primeira busca retorna None, flush falha com IntegrityError,
    # savepoint faz rollback local e nova busca encontra a skill existente.
    chamadas = {"n": 0}
    orig_flush = db_session.flush

    def _flush_com_erro(*args, **kwargs):
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            raise IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed"))
        return orig_flush(*args, **kwargs)

    with patch.object(db_session, "flush", side_effect=_flush_com_erro):
        # Força a criação tentando nome diferente na primeira query simulada:
        orig_query = db_session.query
        query_calls = {"n": 0}

        class _QueryWrapper:
            def __init__(self, q):
                self._q = q

            def filter(self, *args, **kwargs):
                self._q = self._q.filter(*args, **kwargs)
                return self

            def first(self):
                query_calls["n"] += 1
                if query_calls["n"] == 1:
                    return None
                return self._q.first()

        def _query_fake(model):
            return _QueryWrapper(orig_query(model))

        with patch.object(db_session, "query", side_effect=_query_fake):
            obtida = get_or_create_skill(db_session, "docker")

    assert obtida.id == existente.id
    assert chamadas["n"] == 1


def test_cancelar_candidatura_e_excluir_vaga_removem_historico(client, db_session):
    token_emp = _registrar(client, "hist.emp@exemplo.com", "company", "Empresa Hist")
    token_aluno = _registrar(client, "hist.aluno@exemplo.com", "student", "Aluno Hist")

    r_vaga = client.post(
        "/jobs",
        headers=_auth(token_emp),
        json={
            "titulo": "Vaga Hist",
            "modalidade": "Presencial",
            "tipo_contratacao": "CLT",
            "competencias_requeridas": ["Python"],
        },
    )
    job_id = r_vaga.json()["id"]
    student_id = client.get("/students/me", headers=_auth(token_aluno)).json()["id"]

    assert client.post(f"/candidaturas/{job_id}", headers=_auth(token_aluno)).status_code == 201
    assert (
        client.put(
            f"/candidaturas/{job_id}/{student_id}/status",
            headers=_auth(token_emp),
            json={"status": "Em análise"},
        ).status_code
        == 200
    )
    assert db_session.query(models.ApplicationStatusHistory).count() == 2

    # Desistir remove histórico antigo
    assert client.delete(f"/candidaturas/{job_id}", headers=_auth(token_aluno)).status_code == 204
    assert db_session.query(models.ApplicationStatusHistory).count() == 0

    # Candidatar de novo traz apenas o novo histórico ("Pendente")
    assert client.post(f"/candidaturas/{job_id}", headers=_auth(token_aluno)).status_code == 201
    hist = client.get(f"/candidaturas/{job_id}/historico", headers=_auth(token_aluno)).json()
    assert [h["status"] for h in hist] == ["Pendente"]

    # Excluir vaga também remove o histórico relacionado
    assert client.delete(f"/jobs/{job_id}", headers=_auth(token_emp)).status_code == 204
    assert db_session.query(models.Application).count() == 0
    assert db_session.query(models.ApplicationStatusHistory).count() == 0


def test_validacao_enums_retorna_422(client):
    token_emp = _registrar(client, "val.emp@exemplo.com", "company", "Empresa Val")
    token_aluno = _registrar(client, "val.aluno@exemplo.com", "student", "Aluno Val")

    # StudentProfileUpdate
    assert (
        client.put(
            "/students/me",
            headers=_auth(token_aluno),
            json={"disponibilidade": ["Freelancer"]},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/students/me",
            headers=_auth(token_aluno),
            json={"modalidade_preferida": ["Espacial"]},
        ).status_code
        == 422
    )
    # "Todas" é aceito em modalidade_preferida
    assert (
        client.put(
            "/students/me",
            headers=_auth(token_aluno),
            json={"modalidade_preferida": ["Todas", "Remoto"]},
        ).status_code
        == 200
    )

    # JobCreate inválido
    assert (
        client.post(
            "/jobs",
            headers=_auth(token_emp),
            json={
                "titulo": "Dev",
                "modalidade": "Teletransporte",
                "tipo_contratacao": "CLT",
                "competencias_requeridas": ["Python"],
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/jobs",
            headers=_auth(token_emp),
            json={
                "titulo": "Dev",
                "modalidade": "Remoto",
                "tipo_contratacao": "Bico",
                "competencias_requeridas": ["Python"],
            },
        ).status_code
        == 422
    )

    # Job válido para testar JobUpdate e status inválidos
    r_vaga = client.post(
        "/jobs",
        headers=_auth(token_emp),
        json={
            "titulo": "Dev OK",
            "modalidade": "Remoto",
            "tipo_contratacao": "CLT",
            "competencias_requeridas": ["Python"],
        },
    )
    assert r_vaga.status_code == 201
    job_id = r_vaga.json()["id"]

    assert (
        client.put(f"/jobs/{job_id}", headers=_auth(token_emp), json={"modalidade": "Inválida"}).status_code
        == 422
    )
    assert (
        client.put(
            f"/jobs/{job_id}", headers=_auth(token_emp), json={"tipo_contratacao": "Inválido"}
        ).status_code
        == 422
    )

    student_id = client.get("/students/me", headers=_auth(token_aluno)).json()["id"]
    assert client.post(f"/candidaturas/{job_id}", headers=_auth(token_aluno)).status_code == 201
    assert (
        client.put(
            f"/candidaturas/{job_id}/{student_id}/status",
            headers=_auth(token_emp),
            json={"status": "Contratado"},
        ).status_code
        == 422
    )


def _setup_matching(client, db_session, email_prefix: str):
    token_emp = _registrar(client, f"{email_prefix}.emp@exemplo.com", "company", "Empresa Match")
    token_aluno = _registrar(client, f"{email_prefix}.aluno@exemplo.com", "student", "Aluno Match")
    client.put(
        "/students/me",
        headers=_auth(token_aluno),
        json={"curso_senai": "TI", "competencias": ["Python"]},
    )
    r_vaga = client.post(
        "/jobs",
        headers=_auth(token_emp),
        json={
            "titulo": "Dev Match",
            "modalidade": "Remoto",
            "tipo_contratacao": "CLT",
            "competencias_requeridas": ["Python", "SQL"],
        },
    )
    job = db_session.get(models.Job, r_vaga.json()["id"])
    aluno = db_session.query(models.StudentProfile).first()
    return job, aluno


def test_mudanca_prompt_version_invalida_cache_ia(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "fake-key")
    monkeypatch.setattr(ai_matching, "PROMPT_VERSION", "v1")
    job, aluno = _setup_matching(client, db_session, "pv")

    outcome_ia = ai_matching.MatchOutcome(
        score=80.0, method="ia", comuns=["Python"], faltantes=["SQL"], justificativa="ok"
    )
    with patch.object(ai_matching, "calcular_matching", return_value=outcome_ia) as mock_calc:
        r1 = matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
        r2 = matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
        assert mock_calc.call_count == 1
        assert r1["method"] == "ia" and r2["method"] == "ia"

        # Mudou PROMPT_VERSION -> cache "ia" é invalidado
        monkeypatch.setattr(ai_matching, "PROMPT_VERSION", "v2")
        r3 = matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
        assert mock_calc.call_count == 2
        assert r3["method"] == "ia"


def test_cache_fuzzy_com_ia_configurada_recalcula_uma_vez(client, db_session, monkeypatch):
    # Primeiro gera cache no modo fuzzy (sem chave)
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    job, aluno = _setup_matching(client, db_session, "rf")
    r_fuzzy = matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
    assert r_fuzzy["method"] == "fuzzy"

    # Agora configura IA -> deve recalcular mesmo com mesmo conjunto de skills
    monkeypatch.setattr(settings, "anthropic_api_key", "fake-key")
    outcome_ia = ai_matching.MatchOutcome(
        score=90.0, method="ia", comuns=["Python"], faltantes=["SQL"], justificativa="ok ia"
    )
    with patch.object(ai_matching, "calcular_matching", return_value=outcome_ia) as mock_calc:
        r_novo = matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
        assert mock_calc.call_count == 1
        assert r_novo["method"] == "ia"
        # Próxima chamada já usa o cache "ia"
        r_cache = matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
        assert mock_calc.call_count == 1
        assert r_cache["method"] == "ia"


def test_falha_ia_grava_fuzzy_sem_repetir_na_mesma_requisicao(client, db_session, monkeypatch):
    token_emp = _registrar(client, "fail.emp@exemplo.com", "company", "Empresa Fail")
    token_aluno = _registrar(client, "fail.aluno@exemplo.com", "student", "Aluno Fail")
    client.put(
        "/students/me",
        headers=_auth(token_aluno),
        json={"curso_senai": "TI", "competencias": ["Python"]},
    )
    r_vaga = client.post(
        "/jobs",
        headers=_auth(token_emp),
        json={
            "titulo": "Dev Fail",
            "modalidade": "Remoto",
            "tipo_contratacao": "CLT",
            "competencias_requeridas": ["Python", "SQL"],
        },
    )
    job_id = r_vaga.json()["id"]

    # Popula cache como fuzzy previamente
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    assert client.get(f"/matching/{job_id}", headers=_auth(token_emp)).status_code == 200

    # Com IA configurada, falha da Anthropic deve gravar fuzzy e tentar apenas 1 vez
    monkeypatch.setattr(settings, "anthropic_api_key", "fake-key")
    with patch("anthropic.Anthropic") as mock_cls:
        mock_cls.return_value.messages.create.side_effect = RuntimeError("falha simulada")
        r = client.get(f"/matching/{job_id}", headers=_auth(token_emp))

    assert r.status_code == 200
    assert r.json()[0]["method"] == "fuzzy"
    assert mock_cls.return_value.messages.create.call_count == 1
    cache = db_session.query(models.MatchCache).filter_by(job_id=job_id).first()
    assert cache is not None and cache.method == "fuzzy"


def test_frontend_utils_escapa_html():
    frontend_dir = str(Path(__file__).resolve().parent.parent.parent / "frontend")
    if frontend_dir not in sys.path:
        sys.path.insert(0, frontend_dir)
    import utils

    payload = '<script>alert("xss")</script> & \'teste\''
    escaped = utils.escape_html(payload)
    assert "<script>" not in escaped
    assert "&lt;script&gt;" in escaped
    assert "&quot;xss&quot;" in escaped
    assert "&#x27;teste&#x27;" in escaped
    assert "&amp;" in escaped

    tags = utils.tags_html([payload], "tag\" onclick='evil'")
    assert "<script>" not in tags
    assert "&lt;script&gt;" in tags
    assert "onclick=&#x27;evil&#x27;" in tags

    assert "<script>" not in utils.badge_status(payload)
    assert "<script>" not in utils.subtitulo_html(payload)
    assert "<script>" not in utils.texto_suave_html(payload)
    assert "<script>" not in utils.timeline_item_html(payload, payload)
    assert "IA semântica" in utils.badge_metodo("ia")
    assert "Fuzzy match" in utils.badge_metodo("fuzzy")
