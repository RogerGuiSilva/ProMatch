<h1 align="center">ProMatch</h1>

<p align="center">
  <strong>Quais competências aproximam uma pessoa de uma vaga?</strong><br>
  O aluno vê o que já atende e o que falta. A empresa compara perfis para a mesma oportunidade.
</p>

<p align="center">
  <a href="https://github.com/RogerGuiSilva/ProMatch/actions/workflows/ci.yml"><img alt="Status da integração contínua na main" src="https://github.com/RogerGuiSilva/ProMatch/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="./backend/requirements.txt"><img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-2563eb?logo=python&amp;logoColor=white"></a>
  <a href="./backend/app/main.py"><img alt="API FastAPI" src="https://img.shields.io/badge/API-FastAPI-2563eb?logo=fastapi&amp;logoColor=white"></a>
  <a href="./frontend/app.py"><img alt="Interface Streamlit" src="https://img.shields.io/badge/Interface-Streamlit-2563eb?logo=streamlit&amp;logoColor=white"></a>
</p>

<p align="center">
  <a href="#matching-v3">Como o score é calculado</a> ·
  <a href="#arquitetura">Arquitetura</a> ·
  <a href="#testes-e-ci">Testes e CI</a> ·
  <a href="#execucao-local">Executar localmente</a>
</p>

O **ProMatch** conecta alunos de cursos de qualificação profissional a oportunidades de trabalho. A mesma API alimenta duas perspectivas: recomenda vagas ao aluno e ordena candidatos para a empresa. O matching padrão roda **localmente, sem chave de IA**.

[![Ranking da empresa com candidatos ordenados por compatibilidade](./docs/img/ranking.png)](./docs/img/ranking.png)

| [124 testes aprovados](https://github.com/RogerGuiSilva/ProMatch/actions/runs/51396637790) | [69 testes de regressão](./backend/tests/test_matching_regression.py) | [14 cenários controlados](./backend/avaliar_matching.py) |
|:---:|:---:|:---:|
| Suíte completa na CI | Regras do matching v3 | Scores observados iguais aos esperados |

### Duas perspectivas sobre a mesma vaga

| Aluno | Empresa |
|---|---|
| Informa curso, competências, disponibilidade e modalidade preferida. | Publica, edita, ativa e desativa vagas com competências exigidas. |
| Filtra vagas por cargo, cidade, competência, modalidade e contratação. | Compara perfis no ranking e consulta quem se candidatou. |
| Favorita vagas, envia candidaturas e acompanha o histórico de status. | Atualiza o status e acessa os contatos de candidaturas aprovadas. |
| Consulta indicadores de candidaturas, favoritos e compatibilidade. | Acompanha vagas e distribuição de candidaturas por status. |

<details>
<summary><strong>Ver o painel do aluno e a documentação interativa da API</strong></summary>

**Painel do aluno**

[![Dashboard do aluno com indicadores e distribuição de candidaturas](./docs/img/dashboard-aluno.png)](./docs/img/dashboard-aluno.png)

**Swagger UI**

[![Documentação dos endpoints da API FastAPI](./docs/img/swagger.png)](./docs/img/swagger.png)

As capturas são de demonstração e podem apresentar pequenas diferenças de texto em relação à versão atual.

</details>

### Três decisões de engenharia

- **Pontuar por requisito, não por palavra parecida.** Uma competência só entra na disputa pela melhor pontuação depois de passar pelas regras de compatibilidade e nível.
- **Separar ranking de acesso a contatos.** O ranking mostra nome, curso e compatibilidade. E-mail e telefone ficam fora dele, inclusive após a aprovação.
- **Manter o matching disponível sem Claude.** A integração é opcional. Falhas de comunicação ou respostas inválidas acionam o cálculo local, e a resposta identifica o método utilizado.

## Arquitetura

```mermaid
flowchart LR
    U["Aluno ou empresa"] --> UI["Streamlit"]
    UI -->|"HTTP · JSON · Bearer JWT"| API["FastAPI"]
    API -->|"Perfis, vagas e candidaturas"| ORM["SQLAlchemy"]
    ORM --> DB[("SQLite")]
    API --> M["Matching por par aluno–vaga"]
    M -->|"Consulta e grava cache"| ORM
    M -->|"Padrão"| F["RapidFuzz · v3"]
    M -->|"Com chave"| IA["Claude · opcional"]
    IA -.->|"Falha ou resposta inválida"| F
    classDef core fill:#2563eb,stroke:#1d4ed8,color:#fff
    class UI,API,M core
```

A [interface](./frontend/app.py) usa Requests para consumir a [API](./backend/app/main.py). Os [roteadores](./backend/app/routers/) aplicam as regras de acesso e coordenam as operações. O [motor de matching](./backend/app/ai_matching.py) recebe listas de competências, sem depender da interface ou de uma sessão de banco.

## Matching v3

**Exemplo: por que este perfil recebe 70%?** A vaga pede Python avançado, JavaScript e React Native. O aluno informa Py básico, JS e React.

| Requisito | Perfil | Regra aplicada | Pontos |
|---|---|---|---:|
| Python avançado | Py básico | Mesma tecnologia, dois níveis abaixo | 50 |
| JavaScript | JS | Alias equivalente | 100 |
| React Native | React | Tecnologias relacionadas, mas distintas | 60 |
| **Compatibilidade** | | **(50 + 100 + 60) ÷ 3** | **70%** |

O score representa a média das contribuições por requisito. **Não é uma probabilidade de contratação.** Uma correspondência parcial pode somar pontos e continuar na lista de competências faltantes.

1. **Normalizar.** O motor trata acentos, capitalização e aliases sem confundir `C`, `C++` e `C#`.
2. **Consolidar.** Cada tecnologia tem um único peso. Entre duplicatas, prevalece o maior nível declarado em cada lado. Um alias sem nível não apaga um nível explícito.
3. **Comparar.** Para a mesma tecnologia, atender ou superar o nível vale 100 pontos; ficar um ou dois níveis abaixo vale 75 ou 50. Se um dos lados não informa nível, não há penalização.
4. **Selecionar.** Para cada requisito, vale a melhor contribuição elegível. A partir de 82 pontos, o requisito entra em *comuns*. Relações explícitas podem receber crédito parcial a partir de 50 pontos.

**Cache versionado.** O [roteador de matching](./backend/app/routers/matching_router.py) considera as competências, o modo, o modelo e as versões do prompt e do algoritmo. Uma mudança na chave invalida o resultado anterior. É possível forçar o recálculo.

**Claude opcional.** Com `ANTHROPIC_API_KEY` configurada, a API envia as competências ao serviço externo, valida a estrutura da resposta e filtra itens que não pertencem à vaga. O SDK e o fallback foram testados com respostas simuladas, sem chamadas pagas reais.

## Tecnologias por responsabilidade

| Responsabilidade | Tecnologias |
|---|---|
| Interface e dashboards | Streamlit, Requests, Pandas |
| API e validação | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Persistência | SQLAlchemy 2, SQLite |
| Autenticação | PyJWT, HS256, bcrypt |
| Compatibilidade | RapidFuzz, SDK da Anthropic opcional no fluxo de cálculo |
| Qualidade e automação | Pytest, TestClient, GitHub Actions |

Versões fixadas: [backend](./backend/requirements.txt) · [desenvolvimento](./backend/requirements-dev.txt) · [frontend](./frontend/requirements.txt).

## Segurança e integridade dos dados

| Regra | Como é aplicada |
|---|---|
| Identidade e permissão | [JWT com assinatura e expiração obrigatórias](./backend/app/auth.py), senhas com bcrypt e autorização pelo perfil atual no banco. |
| Privacidade | A [empresa proprietária da vaga](./backend/app/routers/applications.py) recebe e-mail e telefone somente quando a candidatura está em `Aprovado`. |
| Consistência | Cadastro e perfil são gravados juntos, assim como candidatura e histórico inicial. [Rollback e chaves estrangeiras](./backend/app/database.py) protegem as operações. |
| Duplicidade | [Restrições de unicidade](./backend/app/models.py) impedem candidaturas e favoritos repetidos para o mesmo par aluno–vaga. |
| Erros de validação | As respostas HTTP 422 identificam o campo e o tipo de erro sem devolver o corpo da requisição. |

## Testes e CI

A [execução do GitHub Actions no commit `a6e9830`](https://github.com/RogerGuiSilva/ProMatch/actions/runs/51396637790) concluiu **124 testes** sem falhas. Os **69 casos de regressão do matching** fazem parte desse total. A avaliação separada de **14 cenários fictícios** apresentou erro absoluto médio de **0,00 ponto percentual** em relação aos valores de referência.

Os resultados verificam regras conhecidas. Não medem a qualidade do ranking em processos seletivos reais.

O [workflow de CI](./.github/workflows/ci.yml) roda em pushes e pull requests para `main`. Usa Ubuntu e Python 3.11, cache do pip, `pip check`, Pytest e avaliação dos scores. Se um cenário divergir, a CI falha.

<details>
<summary><strong>Explorar os testes por risco</strong></summary>

- [Assinatura, expiração e permissões](./backend/tests/test_jwt.py) · [cadastro e autenticação](./backend/tests/test_auth_and_students.py)
- [Privacidade dos contatos](./backend/tests/test_privacy_and_status.py) · [proteção de respostas e logs](./backend/tests/test_erros_seguros.py)
- [Rollback, integridade e consumo concorrente de tokens](./backend/tests/test_transacoes.py)
- [Matching v3](./backend/tests/test_matching_regression.py) · [integração simulada e fallback](./backend/tests/test_ai_matching.py) · [cache e outras regressões](./backend/tests/test_round2.py)

</details>

<a id="execucao-local"></a>
## Execução local

**Pré-requisitos:** Git e CPython 3.11. Use dois terminais e um ambiente virtual por aplicação. Não é necessário instalar um servidor de banco ou configurar uma chave da Anthropic.

```bash
git clone https://github.com/RogerGuiSilva/ProMatch.git
cd ProMatch
```

### 1. API · terminal 1

Escolha o bloco do seu sistema. Os comandos abaixo partem da raiz do repositório e preservam um `.env` já existente.

<details open>
<summary><strong>Windows · PowerShell</strong></summary>

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -c "import secrets; print(secrets.token_hex(32))"
```

</details>

<details>
<summary><strong>Linux / macOS · Bash ou Zsh</strong></summary>

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
test -f .env || cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

</details>

Na primeira instalação, copie o valor gerado para `SECRET_KEY=` em `backend/.env`. Não publique essa chave. Se já houver uma chave válida, mantenha-a para preservar os tokens existentes.

Inicie a API no mesmo terminal:

```bash
python -m uvicorn app.main:app --reload
```

Verifique a [saúde da API](http://localhost:8000/) e abra o [Swagger UI](http://localhost:8000/docs). As tabelas são criadas na inicialização.

### 2. Interface · terminal 2

Abra outro terminal **na raiz do repositório**.

<details open>
<summary><strong>Windows · PowerShell</strong></summary>

```powershell
cd frontend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run app.py
```

</details>

<details>
<summary><strong>Linux / macOS · Bash ou Zsh</strong></summary>

```bash
cd frontend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run app.py
```

</details>

Acesse o [ProMatch local](http://localhost:8501). Para experimentar os dois lados, crie uma conta de empresa e publique uma vaga. Em outra sessão, cadastre um aluno, informe competências e candidate-se. Volte ao painel da empresa e compare o ranking com a lista de candidaturas.

### 3. Dados de demonstração e testes

Execute os comandos abaixo em `backend/` com o ambiente virtual do backend ativado.

**Demonstração opcional:** o [script de carga](./backend/seed_vagas_tech.py) cria uma empresa fictícia e até dez vagas de tecnologia, pulando títulos já cadastrados para essa empresa. Use apenas em um banco local de demonstração: o script grava no banco configurado e utiliza credenciais de exemplo.

```bash
python seed_vagas_tech.py
```

**Validação local:** o arquivo de desenvolvimento já inclui as dependências de execução. Os testes usam SQLite temporário e uma chave gerada para a suíte. O script de avaliação utiliza a configuração local do passo 1 e não consulta o banco.

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest
python avaliar_matching.py
```

## Variáveis de ambiente

O backend lê `backend/.env`. Consulte o [arquivo de exemplo](./backend/.env.example) e as [validações da configuração](./backend/app/config.py).

| Variável | Padrão | Uso |
|---|---|---|
| `SECRET_KEY` | **Obrigatória** | Segredo JWT com pelo menos 32 caracteres. |
| `ENVIRONMENT` | `development` | Aceita `development`, `testing` ou `production`. |
| `DATABASE_URL` | `sqlite:///./promatch.db` | Banco relativo ao diretório de execução. |
| `ALGORITHM` | `HS256` | Único algoritmo JWT aceito. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Validade do token de acesso, em minutos. |
| `CORS_ORIGINS` | `http://localhost:8501,http://127.0.0.1:8501` | Origens permitidas, separadas por vírgula. |
| `DEMO_MODE` | `false` | Quando ativo, permite exibir o token de redefinição na demonstração local. |
| `ANTHROPIC_API_KEY` | Sem chave | Deixe vazia para usar apenas RapidFuzz. A ativação pode gerar custos. |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-6` | Modelo solicitado quando a integração está ativa. |

O ambiente `production` rejeita `DEMO_MODE=true` e CORS com origem universal. No **frontend**, defina `PROMATCH_API_URL` no ambiente do processo Streamlit se a API não estiver em `http://localhost:8000`.

## Limitações conhecidas

- **Proficiência:** não informar o nível pode produzir pontuação maior do que declarar um nível básico. Requisitos compostos ou malformados também podem perder informação na normalização.
- **Escala:** o ranking percorre perfis e grava resultados por par. A paginação da interface não reduz esse processamento.
- **Indicadores:** vagas de mesmo título podem ser agrupadas no painel da empresa. A melhor compatibilidade do aluno pode incluir resultados em cache de vagas inativas.
- **Recuperação de acesso:** há geração, expiração e uso único de tokens, mas não há entrega por e-mail. O fluxo autônomo de demonstração depende de `DEMO_MODE=true`.
- **IA opcional:** a validação do formato da resposta não garante coerência semântica. O ranking não foi avaliado com decisões reais de contratação.

## Origem

O ProMatch nasceu de um desafio **Braskem/SENAI**. O protótipo inicial usava dados fixos no Streamlit. A evolução do projeto acrescentou uma API própria, persistência relacional, dois perfis de acesso e um motor de compatibilidade testável. A referência ao desafio descreve a origem acadêmica do trabalho, não uma adoção comercial pela Braskem.
