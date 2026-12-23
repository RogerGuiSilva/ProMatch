# ProMatch

[![CI](https://github.com/RogerGuiSilva/ProMatch/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/RogerGuiSilva/ProMatch/actions/workflows/ci.yml)

Plataforma full-stack que conecta as competências de pessoas formadas em programas de qualificação profissional a vagas de emprego. Por padrão, o matching roda localmente com **`rapidfuzz`** (rápido, gratuito e sem chave de API), com integração opcional de **matching semântico via IA** (Claude / Anthropic API).

Nasceu para o desafio Braskem/Senai como um protótipo em Streamlit com dados fixos e evoluiu para uma aplicação real: API própria, banco de dados, autenticação e dois perfis de usuário (aluno e empresa).

## Telas

**Ranking de candidatos (empresa)**

![Ranking de candidatos](docs/img/ranking.png)

**Dashboard do aluno**

![Dashboard do aluno](docs/img/dashboard-aluno.png)

**API (Swagger)**

![Documentação da API](docs/img/swagger.png)

*Nota: as imagens em `docs/img/*.png` são capturas de demonstração e podem não refletir pequenos ajustes de texto posteriores.*

## Stack

| Camada | Tecnologias |
|---|---|
| API | Python, FastAPI, SQLAlchemy 2, Pydantic v2 |
| Banco | SQLite (padrão) ou PostgreSQL (trocando `DATABASE_URL` e instalando o driver correspondente, ex.: `psycopg` ou `psycopg2-binary`) |
| Autenticação | JWT (PyJWT, HS256), senhas com bcrypt, redefinição de senha por token |
| Matching padrão | rapidfuzz (local, rápido, gratuito e sem chave de API) |
| IA (opcional) | Anthropic API (Claude) para matching semântico via `ANTHROPIC_API_KEY` |
| Interface | Streamlit consumindo a API via `requests` |

## Decisões de projeto

- **Motor padrão local + IA opcional.** O sistema funciona normalmente sem serviços externos usando `rapidfuzz` (determinístico, rápido e gratuito). Se `ANTHROPIC_API_KEY` estiver configurada, ativa o matching semântico com Claude; se a chamada falhar (rede, cota), cai automaticamente para o modo fuzzy.
- **Cache por par (vaga, aluno).** O score é recalculado quando as competências mudam, quando mudam o modo efetivo (`fuzzy` ↔ `ia`), `ANTHROPIC_MODEL` ou `PROMPT_VERSION`, uma vez por requisição quando a IA está configurada e o cache atual é `fuzzy`, quando a empresa pede **"Recalcular com IA"** ou quando o aluno clica em **"Recalcular compatibilidade"**.
- **Normalização de competências no modo fuzzy.** "C", "Linguagem C" e "C programming language" contam como a mesma coisa: palavras genéricas ("linguagem", "avançado", "curso") são removidas e o núcleo da competência é comparado.
- **Dois perfis com regras próprias.** Empresa publica e gerencia vagas e candidatos; aluno busca, favorita e acompanha candidaturas. O contato do aluno só aparece para a empresa quando a candidatura é marcada como "Aprovado".
- **Segurança e robustez.** Rota pública `GET /students` removida (retorna `404`), `DEMO_MODE=false` por padrão em `/auth/esqueci-senha`, escape de HTML em `frontend/utils.py`, validação de enums contra `constants.py`, cascade de `ApplicationStatusHistory`, timeout de `15s` com proteção contra injeção de prompt na chamada opcional à Anthropic e validação estrita do JSON retornado.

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
│   ├── .env.example        exemplo de variáveis de ambiente
│   ├── requirements.txt    dependências da API
│   ├── requirements-dev.txt dependências de teste
│   ├── seed_vagas_tech.py  popula vagas de demonstração
│   ├── app/
│   │   ├── main.py         ponto de entrada
│   │   ├── config.py       configurações e validação de SECRET_KEY
│   │   ├── constants.py    opções válidas de status e enums
│   │   ├── crud_helpers.py normalização e criação segura de competências
│   │   ├── database.py     engine SQLAlchemy e sessão
│   │   ├── models.py       tabelas e cascades
│   │   ├── schemas.py      validação (Pydantic)
│   │   ├── auth.py         bcrypt + JWT
│   │   ├── ai_matching.py  matching fuzzy (padrão) + Claude opcional
│   │   └── routers/        auth_router.py, students.py, companies.py,
│   │                       jobs.py, matching_router.py, applications.py,
│   │                       favoritos.py, dashboards.py
│   └── tests/              suíte pytest
└── frontend/             Streamlit
    ├── requirements.txt    dependências da interface
    ├── utils.py            helpers com escape de HTML
    └── app.py              interface web
```

## Como rodar localmente

Use **CPython 3.11** (validado com 3.11.9 no Windows) e ambientes virtuais separados para backend e frontend. Confira `python --version` após ativar cada ambiente. Em uma instalação existente, não sobrescreva o arquivo `.env`.

**1. Backend**

Linux/macOS:

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # copie para SECRET_KEY no .env
uvicorn app.main:app --reload
```

Windows (PowerShell):

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # copie para SECRET_KEY no .env
uvicorn app.main:app --reload
```

A API não sobe sem uma `SECRET_KEY` válida (mínimo de 32 caracteres), para que os tokens JWT nunca sejam assinados com uma chave pública.

A API sobe em `http://localhost:8000` (Swagger em `/docs`).

**2. Frontend** (em outro terminal)

Linux/macOS:

```bash
cd frontend
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
streamlit run app.py
```

Windows (PowerShell):

```powershell
cd frontend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
streamlit run app.py
```

Abre em `http://localhost:8501`.

**3. Variáveis de ambiente**

No backend (`backend/.env`) e no frontend:

| Variável | Escopo | Padrão | Descrição |
|---|---|---|---|
| `DATABASE_URL` | Backend | `sqlite:///./promatch.db` | URL do banco de dados (para PostgreSQL, instale também `psycopg` ou `psycopg2-binary`) |
| `SECRET_KEY` | Backend | *(obrigatória)* | Chave JWT com no mínimo 32 caracteres |
| `DEMO_MODE` | Backend | `false` | Se `true`, `/auth/esqueci-senha` retorna o token na resposta (use só localmente, nunca em ambiente real) |
| `ANTHROPIC_API_KEY` | Backend | *(opcional / `None`)* | Ativa o matching semântico com Claude; sem ela, roda no modo `rapidfuzz` |
| `ANTHROPIC_MODEL` | Backend | `claude-sonnet-4-6` | Modelo usado na chamada opcional à API da Anthropic |
| `ALGORITHM` | Backend | `HS256` | Único algoritmo aceito. Tokens HS256 anteriores com `sub` e `exp` válidos continuam funcionando com a mesma chave. |
| `ENVIRONMENT` | Backend | `development` | Em `production`, o modo demonstração e a origem universal são bloqueados. |
| `CORS_ORIGINS` | Backend | `http://localhost:8501,http://127.0.0.1:8501` | Origens do frontend separadas por vírgula |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Backend | `1440` | Tempo de expiração do token JWT em minutos (24h) |
| `PROMATCH_API_URL` | Frontend | `http://localhost:8000` | URL base da API consumida pelo Streamlit |

**4. Matching por IA (opcional)**

Por padrão, o matching já funciona normalmente no modo fuzzy (`rapidfuzz`), sem chave de API nem serviços externos. Se quiser ativar o matching semântico com Claude, defina `ANTHROPIC_API_KEY` no `backend/.env` (a chamada real com chave de API não foi testada nesta versão; o modelo configurado em `config.py` é `claude-sonnet-4-6`).

**5. Redefinição de senha em demonstração local (opcional)**

Por padrão, `DEMO_MODE=false`: a rota `/auth/esqueci-senha` retorna apenas a mensagem genérica, sem expor o token de redefinição. Para demonstrar a redefinição de senha localmente (sem envio de e-mail), defina `DEMO_MODE=true` no `backend/.env` — nunca use isso em um ambiente real.

**6. Testes automatizados**

Com o ambiente do backend ativado, instale `requirements-dev.txt`. Ele inclui as dependências de execução, o pytest e o transporte HTTPX2 do TestClient. O HTTPX usado pelo SDK Anthropic é um pacote separado. Não é necessário definir `PYTHONPATH`, configurar o banco local ou fornecer uma chave da Anthropic. A suíte usa SQLite temporário, instancia o SDK com chave fictícia e simula as chamadas externas.

```bash
cd backend
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest -v
python avaliar_matching.py
```

O script de avaliação usa apenas o matching local e requer a `SECRET_KEY` do backend configurada como no passo 1. Os testes cobrem autenticação, privacidade, respostas de erro, transações, integridade referencial, matching, invalidação de cache e escape de HTML. As versões diretas são fixadas; dependências transitivas podem variar. Além de `pip check`, execute os testes: conflitos de assinatura entre bibliotecas podem não aparecer nos metadados.

**7. Dados de demonstração (opcional)**

Com o `backend/.env` configurado (`SECRET_KEY` válida), o script cria as tabelas automaticamente se ainda não existirem:

```bash
cd backend
python seed_vagas_tech.py
```

Cria uma empresa de demonstração e publica 10 vagas de tecnologia. O script é idempotente: rodar de novo não duplica nada.

## Próximos passos

- Deploy: backend no Render ou Railway, frontend no Streamlit Community Cloud
- PostgreSQL em produção (incluindo o driver correspondente em `backend/requirements.txt`)
- Autocomplete de competências no frontend
- Notificação ao aluno quando surgir vaga com alta compatibilidade
- CI (ex.: GitHub Actions)
