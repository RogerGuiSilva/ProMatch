import math
import os
from datetime import datetime, timezone

import pandas as pd
import requests
import streamlit as st

API_URL = os.environ.get("PROMATCH_API_URL", "http://localhost:8000")

DISPONIBILIDADE_OPCOES = ["Estágio", "CLT", "Jovem Aprendiz", "PJ"]
MODALIDADE_OPCOES = ["Presencial", "Híbrido", "Remoto"]
MODALIDADE_PREFERENCIA_OPCOES = ["Todas"] + MODALIDADE_OPCOES
STATUS_OPCOES = ["Pendente", "Em análise", "Aprovado", "Recusado"]
ITENS_POR_PAGINA = 5

st.set_page_config(layout="wide", page_title="ProMatch")

st.markdown("""
<style>
    :root {
        --cor-primaria: #2563eb;
        --cor-primaria-clara: #eff6ff;
        --cor-texto: #1f2933;
        --cor-texto-suave: #6b7280;
        --cor-borda: #e5e7eb;
        --raio: 14px;
        --sombra: 0 1px 3px rgba(16, 24, 40, 0.08), 0 1px 2px rgba(16, 24, 40, 0.04);
    }

    .card {
        border: 1px solid var(--cor-borda);
        border-radius: var(--raio);
        padding: 22px 24px;
        margin-bottom: 18px;
        box-shadow: var(--sombra);
        background: white;
    }
    .card h3, .card h4 {
        margin-top: 0;
        margin-bottom: 4px;
    }
    .card .subtitulo {
        color: var(--cor-texto-suave);
        font-size: 13.5px;
        margin-bottom: 10px;
    }

    .tag {
        background-color: var(--cor-primaria-clara);
        color: var(--cor-primaria);
        padding: 4px 12px;
        border-radius: 999px;
        margin: 2px 4px 2px 0;
        display: inline-block;
        font-size: 13px;
        font-weight: 500;
    }
    .tag-faltante {
        background-color: #fef2f2;
        color: #b42318;
        padding: 4px 12px;
        border-radius: 999px;
        margin: 2px 4px 2px 0;
        display: inline-block;
        font-size: 13px;
        font-weight: 500;
    }
    .tag-info {
        background-color: #f3f4f6;
        color: #374151;
        padding: 3px 11px;
        border-radius: 999px;
        margin: 2px 4px 2px 0;
        display: inline-block;
        font-size: 12.5px;
    }

    .badge-metodo {
        background-color: #6b7280;
        color: white;
        padding: 3px 11px;
        border-radius: 999px;
        font-size: 11.5px;
        font-weight: 600;
        letter-spacing: .2px;
    }
    .badge-metodo.ia { background-color: #7c3aed; }

    .badge-status {
        padding: 3px 12px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: .2px;
        display: inline-block;
    }
    .badge-status.pendente   { background-color: #f3f4f6; color: #4b5563; }
    .badge-status.em-analise { background-color: #eff6ff; color: #1d4ed8; }
    .badge-status.aprovado   { background-color: #ecfdf3; color: #067647; }
    .badge-status.recusado   { background-color: #fef2f2; color: #b42318; }

    .badge-vaga-ativa   { background-color: #ecfdf3; color: #067647; padding: 3px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; }
    .badge-vaga-inativa { background-color: #f3f4f6; color: #6b7280; padding: 3px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; }

    .texto-suave { color: var(--cor-texto-suave); font-size: 13px; }

    .pagina-info { text-align: center; color: var(--cor-texto-suave); font-size: 13.5px; padding-top: 8px; }

    .timeline-item { border-left: 2px solid var(--cor-borda); padding: 2px 0 2px 14px; margin-left: 4px; font-size: 13px; }
</style>
""", unsafe_allow_html=True)



def init_state():
    st.session_state.setdefault("token", None)
    st.session_state.setdefault("role", None)


def auth_headers() -> dict:
    return {"Authorization": f"Bearer {st.session_state.token}"}


def api_get(path: str, **kwargs):
    return requests.get(f"{API_URL}{path}", headers=auth_headers(), **kwargs)


def api_post(path: str, json: dict | None = None):
    return requests.post(f"{API_URL}{path}", json=json, headers=auth_headers())


def api_put(path: str, json: dict):
    return requests.put(f"{API_URL}{path}", json=json, headers=auth_headers())


def api_delete(path: str):
    return requests.delete(f"{API_URL}{path}", headers=auth_headers())


def fazer_login(email: str, senha: str) -> bool:
    r = requests.post(f"{API_URL}/auth/login", data={"username": email, "password": senha})
    if r.status_code == 200:
        dados = r.json()
        st.session_state.token = dados["access_token"]
        st.session_state.role = dados["role"]
        return True
    st.error(r.json().get("detail", "Falha ao entrar."))
    return False


def logout():
    st.session_state.token = None
    st.session_state.role = None


def tags_html(items: list[str], css_class: str) -> str:
    return "".join(f"<span class='{css_class}'>{item}</span>" for item in items)


def badge_metodo(method: str) -> str:
    classe = "badge-metodo ia" if method == "ia" else "badge-metodo"
    rotulo = "IA semântica" if method == "ia" else "Fuzzy match"
    return f"<span class='{classe}'>{rotulo}</span>"


def badge_status(status: str) -> str:
    classe = {
        "Pendente": "pendente", "Em análise": "em-analise",
        "Aprovado": "aprovado", "Recusado": "recusado",
    }.get(status, "pendente")
    return f"<span class='badge-status {classe}'>{status}</span>"


def tempo_relativo(data_iso: str) -> str:
    try:
        data = datetime.fromisoformat(data_iso)
        if data.tzinfo is None:
            data = data.replace(tzinfo=timezone.utc)
    except ValueError:
        return data_iso[:10]
    agora = datetime.now(timezone.utc)
    delta = agora - data
    segundos = delta.total_seconds()
    if segundos < 3600:
        minutos = max(1, int(segundos // 60))
        return f"há {minutos} min" if minutos > 1 else "há 1 min"
    if segundos < 86400:
        horas = int(segundos // 3600)
        return f"há {horas}h"
    dias = delta.days
    if dias == 0:
        return "hoje"
    if dias == 1:
        return "há 1 dia"
    if dias < 7:
        return f"há {dias} dias"
    if dias < 30:
        semanas = dias // 7
        return f"há {semanas} semana{'s' if semanas > 1 else ''}"
    meses = dias // 30
    return f"há {meses} mês{'es' if meses > 1 else ''}"


def email_valido(email: str) -> bool:
    return bool(email) and "@" in email and "." in email.split("@")[-1]



def fatia_pagina(lista: list, chave: str, tamanho: int = ITENS_POR_PAGINA) -> list:
    total_paginas = max(1, math.ceil(len(lista) / tamanho))
    pagina = min(st.session_state.get(chave, 0), total_paginas - 1)
    st.session_state[chave] = pagina
    inicio = pagina * tamanho
    st.session_state[f"{chave}_total_paginas"] = total_paginas
    return lista[inicio:inicio + tamanho]


def controles_paginacao(chave: str):
    total_paginas = st.session_state.get(f"{chave}_total_paginas", 1)
    if total_paginas <= 1:
        return
    pagina = st.session_state.get(chave, 0)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if st.button("Anterior", key=f"{chave}_prev", disabled=(pagina <= 0), use_container_width=True):
            st.session_state[chave] = pagina - 1
            st.rerun()
    with col2:
        st.markdown(f"<div class='pagina-info'>Página {pagina + 1} de {total_paginas}</div>", unsafe_allow_html=True)
    with col3:
        if st.button("Próxima", key=f"{chave}_next", disabled=(pagina >= total_paginas - 1), use_container_width=True):
            st.session_state[chave] = pagina + 1
            st.rerun()


init_state()



def tela_login():
    if st.session_state.pop("sessao_expirada", False):
        st.warning("Sua sessão expirou, faça login novamente.")

    st.title("ProMatch")
    st.caption("Conectando competências de formados a oportunidades de emprego, com apoio de IA.")

    aba_login, aba_cadastro, aba_esqueci = st.tabs(["Entrar", "Criar conta", "Esqueci minha senha"])

    with aba_login:
        with st.form("form_login"):
            email = st.text_input("E-mail")
            senha = st.text_input("Senha", type="password")
            if st.form_submit_button("Entrar", use_container_width=True):
                if not email or not senha:
                    st.error("Preencha e-mail e senha.")
                else:
                    with st.spinner("Entrando..."):
                        sucesso = fazer_login(email, senha)
                    if sucesso:
                        st.rerun()

    with aba_cadastro:
        with st.form("form_cadastro", clear_on_submit=True):
            tipo = st.radio("Você é:", ["Aluno(a) formado(a)", "Empresa"], horizontal=True)
            nome = st.text_input("Nome completo" if tipo.startswith("Aluno") else "Nome da empresa")
            email = st.text_input("E-mail", key="cad_email")
            senha = st.text_input("Senha (mín. 6 caracteres)", type="password", key="cad_senha")
            confirmar_senha = st.text_input("Confirmar senha", type="password", key="cad_senha2")

            if st.form_submit_button("Criar conta", use_container_width=True):
                erros = []
                if not nome.strip():
                    erros.append("Informe o nome.")
                if not email_valido(email):
                    erros.append("Informe um e-mail válido.")
                if len(senha) < 6:
                    erros.append("A senha precisa ter pelo menos 6 caracteres.")
                if senha != confirmar_senha:
                    erros.append("As senhas não coincidem.")

                if erros:
                    for erro in erros:
                        st.error(erro)
                else:
                    role = "student" if tipo.startswith("Aluno") else "company"
                    with st.spinner("Criando sua conta..."):
                        r = requests.post(
                            f"{API_URL}/auth/register",
                            json={"email": email, "password": senha, "role": role, "nome": nome},
                        )
                    if r.status_code == 201:
                        dados = r.json()
                        st.session_state.token = dados["access_token"]
                        st.session_state.role = dados["role"]
                        st.rerun()
                    else:
                        st.error(r.json().get("detail", "Falha ao cadastrar."))

    with aba_esqueci:
        st.caption("Este projeto não tem envio de e-mail configurado. Pra fins de demonstração, "
                   "o token de redefinição aparece direto na tela (em produção, iria pro seu e-mail).")

        with st.form("form_esqueci_senha"):
            email_esqueci = st.text_input("Seu e-mail")
            if st.form_submit_button("Gerar token de redefinição", use_container_width=True):
                if not email_valido(email_esqueci):
                    st.error("Informe um e-mail válido.")
                else:
                    with st.spinner("Gerando token..."):
                        r = requests.post(f"{API_URL}/auth/esqueci-senha", json={"email": email_esqueci})
                    dados = r.json()
                    st.info(dados["mensagem"])
                    if dados.get("token"):
                        st.code(dados["token"])

        with st.form("form_redefinir_senha"):
            st.write("Já tem o token? Redefina sua senha aqui:")
            token = st.text_input("Token")
            nova_senha = st.text_input("Nova senha (mín. 6 caracteres)", type="password")
            confirmar_nova = st.text_input("Confirmar nova senha", type="password")
            if st.form_submit_button("Redefinir senha", use_container_width=True):
                if len(nova_senha) < 6:
                    st.error("A senha precisa ter pelo menos 6 caracteres.")
                elif nova_senha != confirmar_nova:
                    st.error("As senhas não coincidem.")
                else:
                    with st.spinner("Redefinindo senha..."):
                        r = requests.post(f"{API_URL}/auth/redefinir-senha",
                                           json={"token": token, "nova_senha": nova_senha})
                    if r.status_code == 200:
                        st.success("Senha redefinida! Já pode entrar na aba 'Entrar'.")
                    else:
                        st.error(r.json().get("detail", "Não foi possível redefinir a senha."))



@st.dialog("Meu perfil")
def dialog_perfil_aluno(perfil: dict):
    formulario_perfil_aluno(perfil)


@st.dialog("Meu perfil")
def dialog_perfil_empresa(perfil: dict):
    with st.form("form_perfil_empresa"):
        nome_empresa = st.text_input("Nome da empresa", value=perfil["nome_empresa"])
        st.text_input("E-mail (login)", value=perfil["email"], disabled=True)
        descricao = st.text_area("Descrição", value=perfil["descricao"])
        if st.form_submit_button("Salvar", use_container_width=True):
            with st.spinner("Salvando..."):
                r = api_put("/companies/me", {"nome_empresa": nome_empresa, "descricao": descricao})
            if r.status_code == 200:
                st.success("Perfil salvo!")
                st.rerun()
            else:
                st.error("Não foi possível salvar.")


def barra_lateral_aluno(perfil: dict):
    with st.sidebar:
        st.write(f"Conectado como **{perfil['nome']}** (aluno)")
        if st.button("Meu perfil", use_container_width=True):
            dialog_perfil_aluno(perfil)
        if st.button("Sair", use_container_width=True):
            logout()
            st.rerun()


def barra_lateral_empresa(perfil: dict):
    with st.sidebar:
        st.write(f"Conectado como **{perfil['nome_empresa']}** (empresa)")
        if st.button("Meu perfil", use_container_width=True):
            dialog_perfil_empresa(perfil)
        if st.button("Sair", use_container_width=True):
            logout()
            st.rerun()



def perfil_completo(perfil: dict) -> bool:
    return bool(perfil["curso_senai"].strip()) and len(perfil["competencias"]) > 0


def formulario_perfil_aluno(perfil: dict):
    with st.form("form_perfil_aluno", clear_on_submit=False):
        nome = st.text_input("Nome", value=perfil["nome"])
        st.text_input("E-mail (login)", value=perfil["email"], disabled=True)

        col1, col2 = st.columns(2)
        with col1:
            cidade = st.text_input("Cidade", value=perfil["cidade"])
        with col2:
            telefone = st.text_input("Telefone", value=perfil["telefone"], placeholder="(11) 90000-0000")

        curso = st.text_input("Curso Senai", value=perfil["curso_senai"])
        bio = st.text_area("Sobre você (opcional)", value=perfil["bio"])
        competencias_texto = st.text_area(
            "Competências (uma por linha)",
            value="\n".join(perfil["competencias"]),
            height=150,
            help="Liste suas competências e certificações, uma em cada linha.",
        )

        st.markdown("**Disponibilidade**")
        disponibilidade = []
        cols = st.columns(len(DISPONIBILIDADE_OPCOES))
        for col, opcao in zip(cols, DISPONIBILIDADE_OPCOES):
            with col:
                if st.checkbox(opcao, value=opcao in perfil["disponibilidade"], key=f"disp_{opcao}"):
                    disponibilidade.append(opcao)

        st.markdown("**Modalidade preferida**")
        modalidade_preferida = []
        cols = st.columns(len(MODALIDADE_PREFERENCIA_OPCOES))
        for col, opcao in zip(cols, MODALIDADE_PREFERENCIA_OPCOES):
            with col:
                if st.checkbox(opcao, value=opcao in perfil["modalidade_preferida"], key=f"mod_{opcao}"):
                    modalidade_preferida.append(opcao)

        if st.form_submit_button("Salvar", use_container_width=True):
            competencias = [c.strip() for c in competencias_texto.split("\n") if c.strip()]
            with st.spinner("Salvando perfil..."):
                r = api_put("/students/me", {
                    "nome": nome, "curso_senai": curso, "bio": bio,
                    "cidade": cidade, "telefone": telefone,
                    "disponibilidade": disponibilidade, "modalidade_preferida": modalidade_preferida,
                    "competencias": competencias,
                })
            if r.status_code == 200:
                st.success("Perfil salvo!")
                st.rerun()
            else:
                st.error("Não foi possível salvar o perfil.")


def cartao_vaga_aluno(vaga: dict):
    with st.container():
        st.markdown('<div class="card">', unsafe_allow_html=True)
        col1, col2 = st.columns([4, 1])
        with col1:
            st.markdown(f"### {vaga['titulo']}")
            st.markdown(f"<div class='subtitulo'>{vaga['empresa']}</div>", unsafe_allow_html=True)
            st.write(vaga["descricao"])
            info_tags = [vaga["cidade"], vaga["modalidade"], vaga["tipo_contratacao"]]
            st.markdown(tags_html([t for t in info_tags if t], "tag-info"), unsafe_allow_html=True)
            st.markdown(f"<span class='texto-suave'>Publicada {tempo_relativo(vaga['created_at'])}</span>",
                        unsafe_allow_html=True)
        with col2:
            st.metric("Compatibilidade", f"{vaga['score']:.1f}%")
            st.markdown(badge_metodo(vaga["method"]), unsafe_allow_html=True)

        st.progress(min(int(vaga["score"]), 100))
        if vaga.get("justificativa"):
            st.markdown(f"<span class='texto-suave'>{vaga['justificativa']}</span>", unsafe_allow_html=True)
        if vaga.get("beneficios"):
            st.markdown(f"<span class='texto-suave'>Benefícios: {vaga['beneficios']}</span>", unsafe_allow_html=True)

        with st.expander("Ver detalhes de competências"):
            if vaga["competencias_em_comum"]:
                st.markdown(
                    "**Você já tem:** " + tags_html(vaga["competencias_em_comum"], "tag"),
                    unsafe_allow_html=True,
                )
            if vaga["competencias_faltantes"]:
                st.markdown(
                    "**Falta desenvolver:** " + tags_html(vaga["competencias_faltantes"], "tag-faltante"),
                    unsafe_allow_html=True,
                )
            else:
                st.success("Você já tem todas as competências exigidas!")

        st.write("")
        col_favoritar, col_candidatar = st.columns([1, 2])
        with col_favoritar:
            if vaga["favorito"]:
                if st.button("Remover dos favoritos", key=f"desfav_{vaga['job_id']}", use_container_width=True):
                    api_delete(f"/favoritos/{vaga['job_id']}")
                    st.rerun()
            else:
                if st.button("Favoritar", key=f"fav_{vaga['job_id']}", use_container_width=True):
                    api_post(f"/favoritos/{vaga['job_id']}")
                    st.rerun()
        with col_candidatar:
            if vaga["ja_candidatado"]:
                st.markdown(badge_status(vaga.get("status_candidatura", "Pendente")), unsafe_allow_html=True)
            else:
                if st.button("Candidatar-se", key=f"candidatar_{vaga['job_id']}", type="primary", use_container_width=True):
                    with st.spinner("Enviando candidatura..."):
                        r = api_post(f"/candidaturas/{vaga['job_id']}")
                    if r.status_code == 201:
                        st.success("Candidatura enviada!")
                        st.rerun()
                    else:
                        st.error(r.json().get("detail", "Não foi possível se candidatar."))
        st.markdown("</div>", unsafe_allow_html=True)


def aba_vagas_disponiveis():
    st.subheader("Vagas disponíveis")
    st.caption("Todas as vagas aparecem, sempre priorizando a com melhor compatibilidade.")

    col_cargo, col_cidade, col_comp = st.columns(3)
    with col_cargo:
        busca_cargo = st.text_input("Buscar por cargo", key="busca_cargo")
    with col_cidade:
        busca_cidade = st.text_input("Buscar por cidade", key="busca_cidade")
    with col_comp:
        busca_competencia = st.text_input("Buscar por competência", key="busca_competencia")

    col_modalidade, col_contratacao, col_ordenar = st.columns(3)
    with col_modalidade:
        filtro_modalidade = st.selectbox("Modalidade", ["Todas"] + MODALIDADE_OPCOES, key="filtro_modalidade_vagas")
    with col_contratacao:
        filtro_tipo_contratacao = st.selectbox("Tipo de contratação", ["Todos"] + DISPONIBILIDADE_OPCOES, key="filtro_tipo_contratacao_vagas")
    with col_ordenar:
        ordenar_por = st.selectbox("Ordenar por", ["Melhor compatibilidade", "Mais recentes"], key="ordenar_vagas")

    forcar = st.button("Recalcular compatibilidade")

    params = {"force_refresh": forcar}
    if busca_cargo:
        params["cargo"] = busca_cargo
    if busca_cidade:
        params["cidade"] = busca_cidade
    if busca_competencia:
        params["competencia"] = busca_competencia
    if filtro_modalidade != "Todas":
        params["modalidade"] = filtro_modalidade
    if filtro_tipo_contratacao != "Todos":
        params["tipo_contratacao"] = filtro_tipo_contratacao

    with st.spinner("Calculando compatibilidade com as vagas..."):
        r = api_get("/matching/aluno/vagas-recomendadas", params=params)
        candidaturas = api_get("/candidaturas/minhas").json() if r.status_code == 200 else []

    if r.status_code != 200:
        st.error("Não foi possível carregar as vagas.")
        return

    status_por_vaga = {c["job_id"]: c["status"] for c in candidaturas}
    vagas = r.json()
    if not vagas:
        st.info("Nenhuma vaga encontrada com esses filtros. Tente ajustar a busca.")
        return

    if ordenar_por == "Mais recentes":
        vagas.sort(key=lambda v: v["created_at"], reverse=True)

    for vaga in vagas:
        vaga["status_candidatura"] = status_por_vaga.get(vaga["job_id"], "Pendente")

    pagina_vagas = fatia_pagina(vagas, "pagina_vagas_disponiveis")
    for vaga in pagina_vagas:
        cartao_vaga_aluno(vaga)
    controles_paginacao("pagina_vagas_disponiveis")


def aba_favoritos():
    st.subheader("Vagas favoritas")

    with st.spinner("Carregando favoritos..."):
        favoritos = api_get("/favoritos/minhas").json()

    if not favoritos:
        st.info("Você ainda não favoritou nenhuma vaga. Use o botão 'Favoritar' na lista de vagas.")
        return

    for f in favoritos:
        with st.container():
            st.markdown('<div class="card">', unsafe_allow_html=True)
            col1, col2 = st.columns([4, 1])
            with col1:
                st.markdown(f"### {f['titulo']}")
                st.markdown(f"<div class='subtitulo'>{f['empresa']}</div>", unsafe_allow_html=True)
                info_tags = [f["cidade"], f["modalidade"]]
                st.markdown(tags_html([t for t in info_tags if t], "tag-info"), unsafe_allow_html=True)
                st.markdown(f"<span class='texto-suave'>Favoritada {tempo_relativo(f['criado_em'])}</span>",
                            unsafe_allow_html=True)
            with col2:
                if st.button("Remover", key=f"remover_fav_{f['job_id']}", use_container_width=True):
                    api_delete(f"/favoritos/{f['job_id']}")
                    st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)


def aba_minhas_candidaturas():
    st.subheader("Minhas candidaturas")

    with st.spinner("Carregando suas candidaturas..."):
        r = api_get("/candidaturas/minhas")

    if r.status_code != 200:
        st.error("Não foi possível carregar suas candidaturas.")
        return

    candidaturas = r.json()
    if not candidaturas:
        st.info("Você ainda não se candidatou a nenhuma vaga. Que tal dar uma olhada nas vagas disponíveis?")
        return

    st.caption(f"{len(candidaturas)} candidatura{'s' if len(candidaturas) != 1 else ''} no total.")

    pagina_candidaturas = fatia_pagina(candidaturas, "pagina_minhas_candidaturas")
    for c in pagina_candidaturas:
        with st.container():
            st.markdown('<div class="card">', unsafe_allow_html=True)
            col1, col2 = st.columns([4, 1])
            with col1:
                st.markdown(f"### {c['titulo_vaga']}")
                st.markdown(f"<div class='subtitulo'>{c['empresa']}</div>", unsafe_allow_html=True)
                info_tags = [c["cidade"], c["modalidade"], c["tipo_contratacao"]]
                st.markdown(tags_html([t for t in info_tags if t], "tag-info"), unsafe_allow_html=True)
            with col2:
                st.markdown(badge_status(c["status"]), unsafe_allow_html=True)
                st.markdown(f"<span class='texto-suave'>Enviada {tempo_relativo(c['criado_em'])}</span>",
                            unsafe_allow_html=True)

            with st.expander("Linha do tempo"):
                historico = api_get(f"/candidaturas/{c['job_id']}/historico").json()
                for h in historico:
                    st.markdown(
                        f"<div class='timeline-item'>{badge_status(h['status'])} "
                        f"<span class='texto-suave'>{tempo_relativo(h['criado_em'])}</span></div>",
                        unsafe_allow_html=True,
                    )

            confirmar_key = f"confirmar_cancelamento_{c['job_id']}"
            if st.session_state.get(confirmar_key):
                st.warning("Tem certeza que quer desistir desta candidatura?")
                col_sim, col_nao = st.columns(2)
                with col_sim:
                    if st.button("Sim, desistir", key=f"sim_cancelar_{c['job_id']}", use_container_width=True):
                        r = api_delete(f"/candidaturas/{c['job_id']}")
                        if r.status_code == 204:
                            st.session_state[confirmar_key] = False
                            st.success("Candidatura cancelada.")
                            st.rerun()
                        else:
                            st.error("Não foi possível cancelar.")
                with col_nao:
                    if st.button("Cancelar", key=f"nao_cancelar_{c['job_id']}", use_container_width=True):
                        st.session_state[confirmar_key] = False
                        st.rerun()
            else:
                if st.button("Desistir da candidatura", key=f"desistir_{c['job_id']}"):
                    st.session_state[confirmar_key] = True
                    st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

    controles_paginacao("pagina_minhas_candidaturas")


def aba_dashboard_aluno():
    st.subheader("Dashboard")

    with st.spinner("Carregando estatísticas..."):
        dados = api_get("/dashboard/aluno").json()

    col1, col2, col3 = st.columns(3)
    col1.metric("Candidaturas enviadas", dados["total_candidaturas"])
    col2.metric("Vagas favoritas", dados["total_favoritos"])
    melhor = dados["melhor_compatibilidade"]
    col3.metric("Melhor compatibilidade encontrada", f"{melhor:.0f}%" if melhor is not None else "—")

    if dados["total_candidaturas"] > 0:
        st.write("")
        st.markdown("**Candidaturas por status**")
        df = pd.DataFrame(
            {"quantidade": list(dados["por_status"].values())},
            index=list(dados["por_status"].keys()),
        )
        st.bar_chart(df)


def painel_aluno(perfil: dict):
    st.title(f"Olá, {perfil['nome']}")

    if not perfil_completo(perfil):
        st.write("Complete seu perfil (botão **Meu perfil** na barra lateral) pra começar a ver as vagas mais compatíveis com você.")
        return

    tab_vagas, tab_favoritos, tab_candidaturas, tab_dashboard = st.tabs(
        ["Vagas disponíveis", "Favoritos", "Minhas candidaturas", "Dashboard"]
    )
    with tab_vagas:
        aba_vagas_disponiveis()
    with tab_favoritos:
        aba_favoritos()
    with tab_candidaturas:
        aba_minhas_candidaturas()
    with tab_dashboard:
        aba_dashboard_aluno()



def formulario_vaga(vaga_existente: dict | None = None):
    prefixo_key = f"vaga_{vaga_existente['id']}" if vaga_existente else "nova_vaga"
    valores = vaga_existente or {
        "titulo": "", "descricao": "", "cidade": "", "modalidade": "Presencial",
        "tipo_contratacao": "CLT", "beneficios": "", "competencias_requeridas": [],
    }

    with st.form(f"form_{prefixo_key}", clear_on_submit=(vaga_existente is None)):
        titulo = st.text_input("Cargo", value=valores["titulo"])
        descricao = st.text_area("Descrição", value=valores["descricao"])
        col1, col2 = st.columns(2)
        with col1:
            cidade = st.text_input("Cidade", value=valores["cidade"])
        with col2:
            modalidade = st.radio("Modalidade", MODALIDADE_OPCOES, horizontal=True,
                                   index=MODALIDADE_OPCOES.index(valores["modalidade"]))
        tipo_contratacao = st.radio("Tipo de contratação", DISPONIBILIDADE_OPCOES, horizontal=True,
                                     index=DISPONIBILIDADE_OPCOES.index(valores["tipo_contratacao"]))
        competencias_texto = st.text_area(
            "Competências exigidas (uma por linha)", height=150,
            value="\n".join(valores["competencias_requeridas"]),
        )
        beneficios = st.text_area("Benefícios (opcional)", height=80, value=valores["beneficios"])

        rotulo = "Salvar alterações" if vaga_existente else "Publicar vaga"
        if st.form_submit_button(rotulo, type="primary", use_container_width=True):
            if not titulo.strip():
                st.error("Informe o cargo.")
                return
            competencias = [c.strip() for c in competencias_texto.split("\n") if c.strip()]
            payload = {
                "titulo": titulo, "descricao": descricao, "cidade": cidade,
                "modalidade": modalidade, "tipo_contratacao": tipo_contratacao,
                "beneficios": beneficios, "competencias_requeridas": competencias,
            }
            with st.spinner("Salvando vaga..."):
                if vaga_existente:
                    r = api_put(f"/jobs/{vaga_existente['id']}", payload)
                else:
                    r = api_post("/jobs", payload)

            if r.status_code in (200, 201):
                st.success("Vaga salva com sucesso!")
                st.rerun()
            else:
                st.error("Não foi possível salvar a vaga.")


def aba_minhas_vagas():
    st.subheader("Minhas vagas")

    with st.spinner("Carregando suas vagas..."):
        vagas = api_get("/jobs/minhas").json()
        candidaturas = api_get("/candidaturas/empresa").json()

    if not vagas:
        st.info("Você ainda não publicou nenhuma vaga. Use a aba 'Publicar vaga' para criar a primeira.")
        return

    candidatos_por_vaga = {}
    for c in candidaturas:
        candidatos_por_vaga[c["job_id"]] = candidatos_por_vaga.get(c["job_id"], 0) + 1

    pagina_vagas = fatia_pagina(vagas, "pagina_minhas_vagas")
    for vaga in pagina_vagas:
        with st.container():
            st.markdown('<div class="card">', unsafe_allow_html=True)
            col1, col2 = st.columns([4, 1])
            with col1:
                st.markdown(f"### {vaga['titulo']}")
                info_tags = [vaga["cidade"], vaga["modalidade"], vaga["tipo_contratacao"]]
                st.markdown(tags_html([t for t in info_tags if t], "tag-info"), unsafe_allow_html=True)
                n_candidatos = candidatos_por_vaga.get(vaga["id"], 0)
                st.markdown(
                    f"<span class='texto-suave'>Publicada {tempo_relativo(vaga['created_at'])} · "
                    f"{n_candidatos} candidato{'s' if n_candidatos != 1 else ''}</span>",
                    unsafe_allow_html=True,
                )
            with col2:
                if vaga["ativa"]:
                    st.markdown("<span class='badge-vaga-ativa'>Ativa</span>", unsafe_allow_html=True)
                else:
                    st.markdown("<span class='badge-vaga-inativa'>Inativa</span>", unsafe_allow_html=True)

            col_toggle, col_editar, col_apagar = st.columns(3)
            with col_toggle:
                rotulo_toggle = "Desativar" if vaga["ativa"] else "Ativar"
                if st.button(rotulo_toggle, key=f"toggle_{vaga['id']}", use_container_width=True):
                    r = api_put(f"/jobs/{vaga['id']}", {"ativa": not vaga["ativa"]})
                    if r.status_code == 200:
                        st.rerun()
                    else:
                        st.error("Não foi possível atualizar a vaga.")
            with col_editar:
                if st.button("Editar", key=f"editar_toggle_{vaga['id']}", use_container_width=True):
                    st.session_state[f"editando_{vaga['id']}"] = not st.session_state.get(f"editando_{vaga['id']}", False)
                    st.rerun()
            with col_apagar:
                if st.button("Apagar", key=f"apagar_{vaga['id']}", use_container_width=True):
                    st.session_state[f"confirmar_exclusao_{vaga['id']}"] = True
                    st.rerun()

            if st.session_state.get(f"editando_{vaga['id']}"):
                formulario_vaga(vaga_existente=vaga)

            if st.session_state.get(f"confirmar_exclusao_{vaga['id']}"):
                st.warning("Tem certeza? Isso também apaga as candidaturas recebidas nesta vaga.")
                col_sim, col_nao = st.columns(2)
                with col_sim:
                    if st.button("Sim, apagar", key=f"sim_{vaga['id']}", use_container_width=True):
                        r = api_delete(f"/jobs/{vaga['id']}")
                        if r.status_code == 204:
                            st.session_state[f"confirmar_exclusao_{vaga['id']}"] = False
                            st.success("Vaga apagada.")
                            st.rerun()
                        else:
                            st.error("Não foi possível apagar a vaga.")
                with col_nao:
                    if st.button("Cancelar", key=f"nao_{vaga['id']}", use_container_width=True):
                        st.session_state[f"confirmar_exclusao_{vaga['id']}"] = False
                        st.rerun()

            st.markdown("</div>", unsafe_allow_html=True)

    controles_paginacao("pagina_minhas_vagas")


def aba_ranking():
    with st.spinner("Carregando suas vagas..."):
        minhas_vagas = api_get("/jobs/minhas").json()

    if not minhas_vagas:
        st.info("Você ainda não publicou nenhuma vaga.")
        return

    opcoes = {f"{v['titulo']} (#{v['id']})": v["id"] for v in minhas_vagas}
    escolha = st.selectbox("Selecione a vaga:", list(opcoes.keys()), index=None,
                            placeholder="Escolha uma vaga")

    if not escolha:
        return

    job_id = opcoes[escolha]
    col_a, col_b = st.columns([3, 1])
    with col_b:
        forcar = st.button("Recalcular com IA", use_container_width=True)

    with st.spinner("Calculando ranking..."):
        candidatos_aplicados = {c["student_id"]: c["status"] for c in api_get(f"/candidaturas/vaga/{job_id}").json()}
        r = api_get(f"/matching/{job_id}", params={"force_refresh": forcar})

    if r.status_code != 200:
        st.error("Erro ao calcular o ranking.")
        return

    ranking = r.json()
    st.write("---")
    st.subheader("Ranking de candidatos")
    st.caption(f"Todos os candidatos aparecem, do mais compatível para o menos compatível. "
               f"{len(candidatos_aplicados)} já se candidataram a esta vaga.")

    pagina_ranking = fatia_pagina(ranking, f"pagina_ranking_{job_id}")
    indice_base = st.session_state.get(f"pagina_ranking_{job_id}", 0) * ITENS_POR_PAGINA
    for i, cand in enumerate(pagina_ranking):
        with st.container():
            st.markdown('<div class="card">', unsafe_allow_html=True)
            col1, col2, col3 = st.columns([3, 1, 1])
            with col1:
                st.markdown(f"### {indice_base + i + 1}º - {cand['nome']}")
                st.markdown(f"<div class='subtitulo'>Curso: {cand['curso_senai']}</div>", unsafe_allow_html=True)
                if cand["student_id"] in candidatos_aplicados:
                    st.markdown(badge_status(candidatos_aplicados[cand["student_id"]]), unsafe_allow_html=True)
            with col2:
                st.metric("Compatibilidade", f"{cand['score']:.1f}%")
            with col3:
                st.markdown(badge_metodo(cand["method"]), unsafe_allow_html=True)

            st.progress(min(int(cand["score"]), 100))
            if cand.get("justificativa"):
                st.markdown(f"<span class='texto-suave'>{cand['justificativa']}</span>", unsafe_allow_html=True)

            with st.expander("Ver detalhes de competências"):
                if cand["competencias_em_comum"]:
                    st.markdown(
                        "**Compatíveis:** " + tags_html(cand["competencias_em_comum"], "tag"),
                        unsafe_allow_html=True,
                    )
                if cand["competencias_faltantes"]:
                    st.markdown(
                        "**A desenvolver:** " + tags_html(cand["competencias_faltantes"], "tag-faltante"),
                        unsafe_allow_html=True,
                    )
                else:
                    st.success("Possui todas as competências exigidas!")
            st.markdown("</div>", unsafe_allow_html=True)

    controles_paginacao(f"pagina_ranking_{job_id}")


def aba_candidatos():
    st.subheader("Candidatos")

    with st.spinner("Carregando candidaturas..."):
        candidaturas = api_get("/candidaturas/empresa").json()

    if not candidaturas:
        st.info("Nenhuma candidatura recebida ainda. Assim que alguém se candidatar a uma de suas vagas, aparece aqui.")
        return

    col_busca, col_status = st.columns([2, 1])
    with col_busca:
        busca = st.text_input("Buscar por nome do aluno ou vaga", key="busca_candidatos")
    with col_status:
        filtro_status = st.selectbox("Status", ["Todos"] + STATUS_OPCOES, key="filtro_status_candidatos")

    if busca:
        termo = busca.lower()
        candidaturas = [
            c for c in candidaturas
            if termo in c["nome_aluno"].lower() or termo in c["titulo_vaga"].lower()
        ]
    if filtro_status != "Todos":
        candidaturas = [c for c in candidaturas if c["status"] == filtro_status]

    st.caption(f"{len(candidaturas)} candidatura{'s' if len(candidaturas) != 1 else ''} encontrada{'s' if len(candidaturas) != 1 else ''}.")

    if not candidaturas:
        st.info("Nenhuma candidatura encontrada com esses filtros.")
        return

    pagina_candidaturas = fatia_pagina(candidaturas, "pagina_candidatos_empresa")
    for c in pagina_candidaturas:
        with st.container():
            st.markdown('<div class="card">', unsafe_allow_html=True)
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(f"### {c['nome_aluno']}")
                st.markdown(f"<div class='subtitulo'>Curso: {c['curso_aluno']}</div>", unsafe_allow_html=True)
                st.write(f"Candidatou-se para **{c['titulo_vaga']}**")
                st.markdown(f"<span class='texto-suave'>Enviada {tempo_relativo(c['criado_em'])}</span>",
                            unsafe_allow_html=True)
                if c["status"] == "Aprovado":
                    st.markdown(
                        f"<span class='texto-suave'>Contato: {c['email']} · {c['telefone']}</span>",
                        unsafe_allow_html=True,
                    )
            with col2:
                novo_status = st.selectbox(
                    "Status", STATUS_OPCOES, index=STATUS_OPCOES.index(c["status"]),
                    key=f"status_{c['job_id']}_{c['student_id']}",
                )
                if novo_status != c["status"]:
                    r = api_put(f"/candidaturas/{c['job_id']}/{c['student_id']}/status", {"status": novo_status})
                    if r.status_code == 200:
                        st.rerun()
                    else:
                        st.error("Não foi possível atualizar o status.")
            st.markdown("</div>", unsafe_allow_html=True)

    controles_paginacao("pagina_candidatos_empresa")


def aba_dashboard_empresa():
    st.subheader("Dashboard")

    with st.spinner("Carregando estatísticas..."):
        dados = api_get("/dashboard/empresa").json()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Vagas ativas", dados["vagas_ativas"])
    col2.metric("Vagas inativas", dados["vagas_inativas"])
    col3.metric("Total de vagas", dados["total_vagas"])
    col4.metric("Candidatos recebidos", dados["total_candidatos"])

    if dados["total_candidatos"] > 0:
        st.write("")
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("**Candidatos por status**")
            df_status = pd.DataFrame(
                {"quantidade": list(dados["por_status"].values())},
                index=list(dados["por_status"].keys()),
            )
            st.bar_chart(df_status)
        with col_b:
            st.markdown("**Candidatos por vaga**")
            df_vagas = pd.DataFrame(
                {"quantidade": list(dados["candidatos_por_vaga"].values())},
                index=list(dados["candidatos_por_vaga"].keys()),
            )
            st.bar_chart(df_vagas)


def painel_empresa(perfil: dict):
    st.title("Painel da empresa")

    tab_nova_vaga, tab_minhas_vagas, tab_ranking, tab_candidatos, tab_dashboard = st.tabs(
        ["Publicar vaga", "Minhas vagas", "Ranking de candidatos", "Candidatos", "Dashboard"]
    )
    with tab_nova_vaga:
        formulario_vaga()
    with tab_minhas_vagas:
        aba_minhas_vagas()
    with tab_ranking:
        aba_ranking()
    with tab_candidatos:
        aba_candidatos()
    with tab_dashboard:
        aba_dashboard_empresa()



if not st.session_state.token:
    tela_login()
elif st.session_state.role == "student":
    r = api_get("/students/me")
    if r.status_code != 200:
        logout()
        st.session_state["sessao_expirada"] = True
        st.rerun()
    else:
        perfil = r.json()
        barra_lateral_aluno(perfil)
        painel_aluno(perfil)
else:
    r = api_get("/companies/me")
    if r.status_code != 200:
        logout()
        st.session_state["sessao_expirada"] = True
        st.rerun()
    else:
        perfil = r.json()
        barra_lateral_empresa(perfil)
        painel_empresa(perfil)
