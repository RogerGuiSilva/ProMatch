# ProMatch

Plataforma full-stack que conecta as competências de pessoas formadas em programas de qualificação profissional a vagas de emprego. Por padrão, o matching roda localmente com **`rapidfuzz`** (rápido, gratuito e sem chave de API), com integração opcional de **matching semântico via IA** (Claude / Anthropic API).

Nasceu para o desafio Braskem/Senai como um protótipo em Streamlit com dados fixos e evoluiu para uma aplicação real: API própria, banco de dados, autenticação e dois perfis de usuário (aluno e empresa).

## Telas

**Ranking de candidatos (empresa)**

![Ranking de candidatos](docs/img/ranking.png)

**Dashboard do aluno**

![Dashboard do aluno](docs/img/dashboard-aluno.png)

**API (Swagger)**

![Documentação da API](docs/img/swagger.png)

## Stack

| Camada | Tecnologias |
|---|---|
| API | Python, FastAPI, SQLAlchemy 2, Pydantic v2 |
| Banco | SQLite (padrão) ou PostgreSQL, só trocando `DATABASE_URL` |
| Autenticação | JWT (python-jose), senhas com bcrypt, redefinição de senha por token |
| Matching padrão | rapidfuzz (local, rápido, gratuito e sem chave de API) |
| IA (opcional) | Anthropic API (Claude) para matching semântico via `ANTHROPIC_API_KEY` |
| Interface | Streamlit consumindo a API via `requests` |

## Decisões de projeto

- **Motor padrão local + IA opcional.** O sistema funciona normalmente sem serviços externos usando `rapidfuzz` (determinístico, rápido e gratuito). Se `ANTHROPIC_API_KEY` estiver configurada, ativa o matching semântico com Claude; se a chamada falhar (rede, cota), cai automaticamente para o modo fuzzy.
- **Cache por par (vaga, aluno).** O score só é recalculado quando as competências mudam ou quando a empresa pede "Recalcular com IA", evitando chamadas repetidas e custo desnecessário.
- **Normalização de competências no modo fuzzy.** "C", "Linguagem C" e "C programming language" contam como a mesma coisa: palavras genéricas ("linguagem", "avançado", "curso") são removidas e o núcleo da competência é comparado.
- **Dois perfis com regras próprias.** Empresa publica e gerencia vagas e candidatos; aluno busca, favorita e acompanha candidaturas. O contato do aluno só aparece para a empresa quando a candidatura é marcada como "Aprovado".

## Como o matching funciona

1. **Modo padrão (fuzzy, sem chave):** sem `ANTHROPIC_API_KEY`, o sistema usa similaridade textual com `rapidfuzz` — local, rápido, gratuito e sem depender de serviços externos. Reconhece variações de escrita e termos normalizados.
2. **Modo IA (opcional):** com `ANTHROPIC_API_KEY` definida no `.env`, cada comparação aluno x vaga é enviada à API da Anthropic (Claude), que entende equivalências semânticas (ex.: "Excel Avançado" ≈ "Domínio de planilhas eletrônicas") e devolve um score de 0 a 100, as competências em comum, as que faltam e uma justificativa curta. Em caso de erro, volta automaticamente para `rapidfuzz`. *(A chamada real à API da Anthropic ainda não foi testada com uma chave nesta versão.)*
3. Os resultados ficam em cache e alimentam o ranking de candidatos de cada vaga.

## Funcionalidades

**Aluno**
- Perfil editável (curso, competências, disponibilidade e modalidade preferida)
- Busca de vagas por cargo, cidade, competência, modalidade e tipo de contratação, ordenada por compatibilidade ou data
- Candidatura (sem duplicar), favoritos, acompanhamento de status e linha do tempo da candidatura
- Dashboard pessoal

**Empresa**
- Publicação, edição, ativação/desativação e exclusão de vagas
- Ranking de candidatos por vaga, com competências em comum e faltantes
- Gestão de candidaturas (Pendente, Em análise, Aprovado, Recusado) com busca e filtros
- Dashboard com vagas e candidatos por status

**Geral**
- Cadastro, login e redefinição de senha
- Listas paginadas
- Documentação interativa da API (Swagger) em `/docs`

## Estrutura

```
.
├── backend/              FastAPI + SQLAlchemy
│   ├── app/
│   │   ├── main.py           ponto de entrada
│   │   ├── models.py         tabelas
│   │   ├── schemas.py        validação (Pydantic)
│   │   ├── auth.py           bcrypt + JWT
│   │   ├── ai_matching.py    matching com Claude + fallback fuzzy
│   │   └── routers/          auth, students, companies, jobs, matching,
│   │                         candidaturas, favoritos, dashboard
│   └── seed_vagas_tech.py    popula vagas de demonstração
└── frontend/             Streamlit
    └── app.py
```

## Como rodar localmente

Use ambientes virtuais separados para backend e frontend, porque as dependências podem conflitar.

**1. Backend**

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # copie o resultado
# cole o valor em SECRET_KEY no arquivo .env (obrigatório)
uvicorn app.main:app --reload
```

A API não sobe sem uma `SECRET_KEY` válida (mínimo de 32 caracteres), para que os tokens JWT nunca sejam assinados com uma chave pública.

A API sobe em `http://localhost:8000` (Swagger em `/docs`).

**2. Frontend** (em outro terminal)

```bash
cd frontend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Abre em `http://localhost:8501`.

**3. Matching por IA (opcional)**

Por padrão, o matching já funciona normalmente no modo fuzzy (`rapidfuzz`), sem chave de API nem serviços externos. Se quiser ativar o matching semântico com Claude, defina `ANTHROPIC_API_KEY` no `backend/.env` (a chamada real com chave de API não foi testada nesta versão; o modelo configurado em `config.py` é `claude-sonnet-4-6`).

**4. Redefinição de senha em demonstração local (opcional)**

Por padrão, `DEMO_MODE=false`: a rota `/auth/esqueci-senha` retorna apenas a mensagem genérica, sem expor o token de redefinição. Para demonstrar a redefinição de senha localmente (sem envio de e-mail), defina `DEMO_MODE=true` no `backend/.env` — nunca use isso em um ambiente real.

**5. Testes automatizados**

As dependências de teste ficam separadas em `backend/requirements-dev.txt`. Os testes usam SQLite temporário e mocks da API da Anthropic (a chamada real com chave de produção ainda não foi validada; o modelo configurado em `config.py` é `claude-sonnet-4-6`):

```bash
cd backend
pip install -r requirements-dev.txt
pytest -v
```

Os testes cobrem também a remoção de `GET /students`, o fluxo de `DEMO_MODE` em `/auth/esqueci-senha`, o fallback/validação do matching e a restrição de contato do aluno para a empresa (exposto apenas quando o status é `"Aprovado"`).

**6. Dados de demonstração (opcional)**

Com o backend já executado uma vez:

```bash
cd backend
python seed_vagas_tech.py
```

Cria uma empresa de demonstração e publica 10 vagas de tecnologia. O script é idempotente: rodar de novo não duplica nada.

## Próximos passos

- Deploy: backend no Render ou Railway, frontend no Streamlit Community Cloud
- PostgreSQL em produção
- Autocomplete de competências no frontend
- Notificação ao aluno quando surgir vaga com alta compatibilidade
- Restringir o CORS (hoje aberto, adequado só para demonstração)
- Testes automatizados e CI
