import pytest


def _registrar(client, email: str, role: str, nome: str, password: str = "senha123") -> str:
    r = client.post(
        "/auth/register",
        json={"email": email, "password": password, "role": role, "nome": nome},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _criar_cenario(client):
    token_empresa_a = _registrar(client, "empresa.a@exemplo.com", "company", "Empresa A")
    token_empresa_b = _registrar(client, "empresa.b@exemplo.com", "company", "Empresa B")

    r_vaga = client.post(
        "/jobs",
        headers=_auth(token_empresa_a),
        json={
            "titulo": "Dev Python",
            "descricao": "API FastAPI",
            "cidade": "São Paulo",
            "modalidade": "Remoto",
            "tipo_contratacao": "CLT",
            "competencias_requeridas": ["Python", "SQL"],
        },
    )
    assert r_vaga.status_code == 201, r_vaga.text
    job_id = r_vaga.json()["id"]

    status_list = ["Pendente", "Em análise", "Recusado", "Aprovado"]
    alunos = {}
    for idx, st in enumerate(status_list, start=1):
        email = f"aluno.{idx}.privado@senai-teste.com"
        telefone = f"(11) 98888-000{idx}"
        token = _registrar(client, email, "student", f"Aluno {idx}")
        r_upd = client.put(
            "/students/me",
            headers=_auth(token),
            json={
                "curso_senai": "Desenvolvimento de Sistemas",
                "telefone": telefone,
                "competencias": ["Python", "SQL"],
            },
        )
        assert r_upd.status_code == 200, r_upd.text
        student_id = r_upd.json()["id"]

        r_cand = client.post(f"/candidaturas/{job_id}", headers=_auth(token))
        assert r_cand.status_code == 201, r_cand.text
        # Aluno continua vendo os próprios dados ao se candidatar
        assert email in r_cand.text
        assert telefone in r_cand.text

        if st != "Pendente":
            r_st = client.put(
                f"/candidaturas/{job_id}/{student_id}/status",
                headers=_auth(token_empresa_a),
                json={"status": st},
            )
            assert r_st.status_code == 200, r_st.text

        alunos[st] = {
            "id": student_id,
            "email": email,
            "telefone": telefone,
            "token": token,
        }

    return {
        "job_id": job_id,
        "token_empresa_a": token_empresa_a,
        "token_empresa_b": token_empresa_b,
        "alunos": alunos,
    }


def _assert_sem_contato(response_text: str, aluno: dict):
    assert aluno["email"] not in response_text
    assert aluno["telefone"] not in response_text


def _assert_com_contato(response_text: str, aluno: dict):
    assert aluno["email"] in response_text
    assert aluno["telefone"] in response_text


def test_contato_visivel_apenas_para_aprovado_em_candidaturas_vaga_e_empresa(client):
    c = _criar_cenario(client)
    job_id = c["job_id"]
    headers_a = _auth(c["token_empresa_a"])

    for url in (f"/candidaturas/vaga/{job_id}", "/candidaturas/empresa"):
        r = client.get(url, headers=headers_a)
        assert r.status_code == 200, r.text
        texto = r.text
        for st, aluno in c["alunos"].items():
            if st == "Aprovado":
                _assert_com_contato(texto, aluno)
            else:
                _assert_sem_contato(texto, aluno)


def test_ranking_matching_nunca_expoe_contato_do_aluno(client):
    c = _criar_cenario(client)
    job_id = c["job_id"]
    headers_a = _auth(c["token_empresa_a"])

    r = client.get(f"/matching/{job_id}", headers=headers_a)
    assert r.status_code == 200, r.text
    for aluno in c["alunos"].values():
        _assert_sem_contato(r.text, aluno)


def test_put_status_expoe_contato_somente_quando_aprovado(client):
    c = _criar_cenario(client)
    job_id = c["job_id"]
    headers_a = _auth(c["token_empresa_a"])
    aluno = c["alunos"]["Pendente"]

    for st in ("Pendente", "Em análise", "Recusado"):
        r = client.put(
            f"/candidaturas/{job_id}/{aluno['id']}/status",
            headers=headers_a,
            json={"status": st},
        )
        assert r.status_code == 200, r.text
        _assert_sem_contato(r.text, aluno)

    r_aprovado = client.put(
        f"/candidaturas/{job_id}/{aluno['id']}/status",
        headers=headers_a,
        json={"status": "Aprovado"},
    )
    assert r_aprovado.status_code == 200, r_aprovado.text
    _assert_com_contato(r_aprovado.text, aluno)

    # Ao sair de Aprovado, deixa de expor novamente
    r_volta = client.put(
        f"/candidaturas/{job_id}/{aluno['id']}/status",
        headers=headers_a,
        json={"status": "Recusado"},
    )
    assert r_volta.status_code == 200, r_volta.text
    _assert_sem_contato(r_volta.text, aluno)


def test_aluno_continua_vendo_proprios_dados(client):
    c = _criar_cenario(client)
    aluno = c["alunos"]["Pendente"]
    r = client.get("/candidaturas/minhas", headers=_auth(aluno["token"]))
    assert r.status_code == 200, r.text
    _assert_com_contato(r.text, aluno)


def test_outra_empresa_nao_acessa_candidaturas_e_erros_nao_vazam_contato(client):
    c = _criar_cenario(client)
    job_id = c["job_id"]
    aluno_aprovado = c["alunos"]["Aprovado"]
    aluno_pendente = c["alunos"]["Pendente"]
    headers_a = _auth(c["token_empresa_a"])
    headers_b = _auth(c["token_empresa_b"])
    headers_aluno = _auth(aluno_pendente["token"])

    # Empresa B não acessa vagas/candidaturas da Empresa A (404)
    r_b_vaga = client.get(f"/candidaturas/vaga/{job_id}", headers=headers_b)
    assert r_b_vaga.status_code == 404
    r_b_match = client.get(f"/matching/{job_id}", headers=headers_b)
    assert r_b_match.status_code == 404
    r_b_put = client.put(
        f"/candidaturas/{job_id}/{aluno_aprovado['id']}/status",
        headers=headers_b,
        json={"status": "Recusado"},
    )
    assert r_b_put.status_code == 404
    r_b_emp = client.get("/candidaturas/empresa", headers=headers_b)
    assert r_b_emp.status_code == 200 and r_b_emp.json() == []

    # 403 (aluno tentando rotas de empresa)
    r_403_vaga = client.get(f"/candidaturas/vaga/{job_id}", headers=headers_aluno)
    assert r_403_vaga.status_code == 403
    r_403_emp = client.get("/candidaturas/empresa", headers=headers_aluno)
    assert r_403_emp.status_code == 403
    r_403_match = client.get(f"/matching/{job_id}", headers=headers_aluno)
    assert r_403_match.status_code == 403
    r_403_put = client.put(
        f"/candidaturas/{job_id}/{aluno_aprovado['id']}/status",
        headers=headers_aluno,
        json={"status": "Aprovado"},
    )
    assert r_403_put.status_code == 403

    # 422 (status inválido)
    r_422 = client.put(
        f"/candidaturas/{job_id}/{aluno_aprovado['id']}/status",
        headers=headers_a,
        json={"status": "StatusInvalido"},
    )
    assert r_422.status_code == 422

    for resp in (r_b_vaga, r_b_match, r_b_put, r_403_vaga, r_403_emp, r_403_match, r_403_put, r_422):
        for aluno in c["alunos"].values():
            _assert_sem_contato(resp.text, aluno)
