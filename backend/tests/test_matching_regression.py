from itertools import combinations, permutations
from unittest.mock import patch

import pytest

from app import ai_matching, models
from app.config import settings
from app.routers import matching_router


@pytest.mark.parametrize(
    "skill",
    [
        "C",
        "C++",
        "C#",
        ".NET",
        "ASP.NET",
        "Node.js",
        "Next.js",
        "React",
        "React Native",
        "Java",
        "JavaScript",
        "TypeScript",
        "SQL",
        "MySQL",
        "PostgreSQL",
        "NoSQL",
    ],
)
def test_match_exato_preserva_identidade_tecnica(skill):
    outcome = ai_matching._match_fuzzy([skill], [skill])
    assert outcome.score == 100.0
    assert outcome.comuns == [skill]
    assert outcome.faltantes == []


@pytest.mark.parametrize(
    "aluno, vaga",
    [
        ("C", "C++"),
        ("C++", "C"),
        ("C", "C#"),
        ("C#", "C"),
        ("C++", "C#"),
        ("C#", "C++"),
        ("Java", "JavaScript"),
        ("JavaScript", "Java"),
        ("SQL", "NoSQL"),
        ("NoSQL", "SQL"),
        ("Node.js", "Next.js"),
        ("Next.js", "Node.js"),
        ("Foo", "Foo++"),
        ("Bar", "Bar#"),
    ],
)
def test_sem_falso_positivo_entre_tecnologias_distintas(aluno, vaga):
    outcome = ai_matching._match_fuzzy([aluno], [vaga])
    assert outcome.score == 0.0
    assert outcome.comuns == []
    assert outcome.faltantes == [vaga]


@pytest.mark.parametrize(
    "aluno, vaga",
    [
        ("JS", "JavaScript"),
        ("TS", "TypeScript"),
        ("Python", "Linguagem Python"),
        ("Linguagem Python", "Python"),
        ("NodeJS", "Node.js"),
        ("Postgres", "PostgreSQL"),
        ("C Sharp", "C#"),
        ("C Plus Plus", "C++"),
        ("C programming language", "C"),
        ("ReactJS", "React"),
        ("NextJS", "Next.js"),
        ("dotnet", ".NET"),
        ("k8s", "Kubernetes"),
        ("PowerBI", "Microsoft Power BI"),
    ],
)
def test_aliases_equivalentes_retornam_100(aluno, vaga):
    outcome = ai_matching._match_fuzzy([aluno], [vaga])
    assert outcome.score == 100.0
    assert outcome.comuns == [vaga]
    assert outcome.faltantes == []


def test_tecnologias_relacionadas_parciais_nao_sao_identicas():
    # React vs React Native: relacionadas, mas não equivalentes completas (não entra em comuns)
    r_react = ai_matching._match_fuzzy(["React"], ["React Native"])
    assert r_react.comuns == []
    assert r_react.faltantes == ["React Native"]
    assert 0.0 < r_react.score < 82.0

    # SQL (vaga) coberto parcialmente/alto por PostgreSQL (candidato) vs inverso
    r_pg_atende_sql = ai_matching._match_fuzzy(["PostgreSQL"], ["SQL"])
    r_sql_para_pg = ai_matching._match_fuzzy(["SQL"], ["PostgreSQL"])
    assert r_pg_atende_sql.score > r_sql_para_pg.score
    assert r_sql_para_pg.comuns == []
    assert r_pg_atende_sql.comuns == ["SQL"]


def test_maiusculas_minusculas_e_acentuacao():
    outcome = ai_matching._match_fuzzy(
        ["logica de programacao", "POSTGRES", "EXCEL AVANCADO"],
        ["Lógica de Programação", "PostgreSQL", "Excel básico"],
    )
    assert outcome.score == 100.0
    assert len(outcome.comuns) == 3
    assert outcome.faltantes == []


def test_niveis_de_conhecimento():
    # Avançado atende básico e intermediário
    assert ai_matching._match_fuzzy(["Excel avançado"], ["Excel básico"]).score == 100.0
    assert ai_matching._match_fuzzy(["Excel avançado"], ["Excel intermediário"]).score == 100.0

    # Básico NÃO atende integralmente avançado; intermediário fica acima de básico
    r_bas_av = ai_matching._match_fuzzy(["Excel básico"], ["Excel avançado"])
    r_int_av = ai_matching._match_fuzzy(["Excel intermediário"], ["Excel avançado"])
    assert r_bas_av.comuns == []
    assert r_int_av.comuns == []
    assert 0.0 < r_bas_av.score < r_int_av.score < 100.0

    # Não informado não sofre penalidade arbitrária
    assert ai_matching._match_fuzzy(["Excel"], ["Excel básico"]).score == 100.0
    assert ai_matching._match_fuzzy(["Excel"], ["Excel avançado"]).score == 100.0
    assert ai_matching._match_fuzzy(["Python avançado"], ["Python"]).score == 100.0


def test_duplicadas_e_vazias():
    outcome = ai_matching._match_fuzzy(
        ["", "   ", "Python", "python", " PYTHON "],
        ["", "   ", "Python", "python", "SQL", "SQL"],
    )
    assert outcome.comuns == ["Python"]
    assert outcome.faltantes == ["SQL"]
    assert outcome.score == 50.0


def test_competencias_desconhecidas():
    # Tecnologias desconhecidas distintas não recebem crédito parcial acidental
    assert ai_matching._match_fuzzy(["Rust"], ["Ruby"]).score == 0.0
    assert ai_matching._match_fuzzy(["Zabbix"], ["Prometheus"]).score == 0.0
    # Pequeno erro de digitação continua sendo reconhecido pelo RapidFuzz
    r_typo = ai_matching._match_fuzzy(["Pythom"], ["Python"])
    assert r_typo.comuns == ["Python"]


def test_vaga_sem_requisitos_e_candidato_sem_competencias():
    r_sem_vaga = ai_matching._match_fuzzy(["Python"], [])
    assert r_sem_vaga.score == 100.0
    assert r_sem_vaga.comuns == []
    assert r_sem_vaga.faltantes == []

    r_sem_aluno = ai_matching._match_fuzzy([], ["Python", "SQL"])
    assert r_sem_aluno.score == 0.0
    assert r_sem_aluno.comuns == []
    assert r_sem_aluno.faltantes == ["Python", "SQL"]


def test_score_sempre_entre_0_e_100():
    pares = [
        (["C", "C++", "C#"], ["C", "C++", "C#"]),
        (["", "   "], ["Java", "JavaScript"]),
        (["Excel básico"], ["Excel avançado"]),
        (["Rust"], ["Ruby"]),
        ([], []),
        (["Python"], []),
        ([], ["Python"]),
    ]
    for aluno, vaga in pares:
        outcome = ai_matching._match_fuzzy(aluno, vaga)
        assert 0.0 <= outcome.score <= 100.0


def test_invalidacao_cache_por_fuzzy_algo_version(client, db_session, monkeypatch):
    versao_atual = ai_matching.FUZZY_ALGO_VERSION
    assert versao_atual not in {"v1", "v2"}
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    monkeypatch.setattr(ai_matching, "FUZZY_ALGO_VERSION", "v1")

    token_emp = client.post(
        "/auth/register",
        json={"email": "algo.emp@exemplo.com", "password": "senha123", "role": "company", "nome": "Emp"},
    ).json()["access_token"]
    token_aluno = client.post(
        "/auth/register",
        json={"email": "algo.aluno@exemplo.com", "password": "senha123", "role": "student", "nome": "Aluno"},
    ).json()["access_token"]

    client.put(
        "/students/me",
        headers={"Authorization": f"Bearer {token_aluno}"},
        json={"curso_senai": "TI", "competencias": ["C"]},
    )
    job_id = client.post(
        "/jobs",
        headers={"Authorization": f"Bearer {token_emp}"},
        json={
            "titulo": "Dev C++",
            "modalidade": "Remoto",
            "tipo_contratacao": "CLT",
            "competencias_requeridas": ["C++"],
        },
    ).json()["id"]

    job = db_session.get(models.Job, job_id)
    aluno = db_session.query(models.StudentProfile).first()

    with patch.object(ai_matching, "calcular_matching", wraps=ai_matching.calcular_matching) as spy:
        matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
        matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
        assert spy.call_count == 1

        # Mudança na versão do algoritmo invalida o cache anterior automaticamente
        monkeypatch.setattr(ai_matching, "FUZZY_ALGO_VERSION", "v2")
        r = matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
        assert spy.call_count == 2
        assert r["score"] == 0.0

        # Mesmo com entradas idênticas, um score legado não pode sobreviver à v3.
        db_session.query(models.MatchCache).one().score = 99.0
        db_session.commit()
        monkeypatch.setattr(ai_matching, "FUZZY_ALGO_VERSION", versao_atual)
        for _ in range(2):
            r = matching_router._obter_ou_calcular(db_session, job, aluno, force_refresh=False)
            assert r["score"] == 0.0
        assert spy.call_count == 3


@pytest.mark.parametrize("extra", [None, "Pythonista", "Pythonscript", "Pythonaa", "Pythom"])
def test_aproximacao_nao_substitui_proficiencia(extra):
    aluno = ["Python básico"] + ([extra] if extra else [])
    for ordem in permutations(aluno):
        resultado = ai_matching._match_fuzzy(list(ordem), ["Python avançado"])
        assert resultado.score == 50.0
        assert resultado.faltantes == ["Python avançado"]
        assert resultado.comuns == []


@pytest.mark.parametrize("aluno,vaga,esperado", [
    (["Pythonaa"], ["Python"], 0),
    (["JavaScriptX"], ["JavaScript"], 0),
    (["BibliotecaX"], ["BibliotecaY"], 0),
    (["React", "React NativeX"], ["React Native"], 60),
    (["SQL", "PostgreSQLX"], ["PostgreSQL"], 65),
    (["Postgres básico", "MySQL intermediário"], ["SQL avançado"], 67.5),
    (["Py", "Python básico"], ["Python avançado"], 50),
    (["Py básico", "Python intermediário"], ["Python avançado"], 75),
    (["Py"], ["Python básico", "Py avançado"], 100),
])
def test_contribuicao_elegivel(aluno, vaga, esperado):
    assert ai_matching._match_fuzzy(aluno, vaga).score == esperado


def test_ordem_aliases_e_niveis_nao_duplicam_pesos():
    aluno = ["Python básico", "Py", "JS"]
    vaga = ["Py básico", "Python avançado", "JavaScript", "SQL"]
    referencia = ai_matching._match_fuzzy(["Python básico", "JS"], vaga[1:])
    assert referencia.score == 50.0
    assert referencia.comuns == ["JavaScript"]
    assert referencia.faltantes == ["Python avançado", "SQL"]
    for perfil in permutations(aluno):
        for requisitos in permutations(vaga):
            assert ai_matching._match_fuzzy(list(perfil), list(requisitos)) == referencia


def test_duplicatas_equivalentes_e_entradas_vazias():
    for aluno, esperado in [
        ([], 0), (["", " "], 0), (["Py"], 50), (["Python", "PY", "Linguagem Python"], 50)
    ]:
        resultado = ai_matching._match_fuzzy(aluno, ["Python", "Python", "Py", "SQL", ""])
        assert resultado.score == esperado
        assert len(resultado.comuns + resultado.faltantes) == 2
        assert ai_matching._match_fuzzy(aluno, ["", " "]).score == 100.0


def test_monotonia_e_limites_em_subconjuntos_de_competencias():
    requisitos = ["Python avançado", "SQL", "React Native", "C++"]
    skills = ["Py básico", "Python intermediário", "Postgres", "React", "CPP"]
    for tamanho in range(len(skills) + 1):
        for grupo in combinations(skills, tamanho):
            aluno = list(grupo)
            base = ai_matching._match_fuzzy(aluno, requisitos)
            assert 0 <= base.score <= 100
            for extra in skills:
                assert ai_matching._match_fuzzy(aluno + [extra], requisitos).score >= base.score
            ruido = ["Pythonaa", "NoSQL", "C#", "React NativeX"]
            com_ruido = ai_matching._match_fuzzy(aluno + ruido, requisitos)
            assert com_ruido.score == base.score
            assert com_ruido.comuns == base.comuns
            assert com_ruido.faltantes == base.faltantes
            # O perfil deixou de ser vazio, ainda que nada do que informou sirva.
            assert com_ruido.justificativa is None
