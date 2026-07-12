# ProMatch

Sistema que conecta as competências de pessoas formadas em programas de qualificação
profissional (originalmente pensado para o desafio Braskem/Senai) a vagas de emprego,
usando IA para fazer um matching semântico entre o que o candidato sabe e o que a vaga exige.

Evoluído a partir de um protótipo em Streamlit (dados fixos, matching por interseção de
strings) para uma aplicação real: **API própria com banco de dados e autenticação**, e um
**motor de matching semântico com Claude** (com fallback determinístico, para nunca depender
100% da IA).

## Arquitetura

```
promatch/
├── backend/          FastAPI + SQLAlchemy + SQLite/Postgres
│   └── app/
│       ├── main.py           ponto de entrada da API
│       ├── models.py         tabelas (User, StudentProfile, CompanyProfile, Job, Skill...)
│       ├── schemas.py        validação de entrada/saída (Pydantic)
│       ├── auth.py           hashing de senha (bcrypt) + JWT
│       ├── ai_matching.py    matching via Claude, com fallback fuzzy (rapidfuzz)
│       └── routers/          rotas: auth, students, companies, jobs, matching,
│                              candidaturas, favoritos, dashboards
└── frontend/         Streamlit, consome a API via requests
    └── app.py
```

### Como funciona o matching

1. Se `ANTHROPIC_API_KEY` estiver configurada, cada comparação (aluno x vaga) é enviada
   para o Claude, que entende sinônimos e equivalências (ex: "Excel Avançado" ≈ "Domínio de
   planilhas eletrônicas") e retorna um score de 0 a 100, competências em comum, faltantes e
   uma justificativa curta.
2. Se a chave não estiver configurada, ou se a chamada à IA falhar por qualquer motivo
   (rede, cota, etc.), o sistema cai automaticamente para uma comparação textual por
   similaridade (`rapidfuzz`) — determinística, sem custo e sem dependência de rede. O app
   nunca quebra por causa da IA. Esse modo já reconhece variações de escrita da mesma
   competência (ex: "C", "Linguagem C", "C language" e "C programming language" contam
   como a mesma coisa), removendo palavras genéricas ("linguagem", "avançado", "curso"...)
   e comparando o núcleo da competência. Sinônimos sem palavras em comum (ex: "Excel
   Avançado" ~ "Domínio de planilhas eletrônicas") só são pegos no modo IA.
3. Resultados são cacheados por par (vaga, aluno) e só recalculados se as competências
   mudarem, ou se a empresa clicar em "Recalcular com IA" no frontend.

## Funcionalidades

- **Perfil do aluno** (editável na barra lateral): nome, e-mail (login), cidade, telefone,
  curso, competências, disponibilidade (Estágio/CLT/Jovem Aprendiz/PJ — pode marcar mais de
  uma) e modalidade preferida (Presencial/Híbrido/Remoto/Todas — pode marcar mais de uma).
- **Perfil da empresa** (editável na barra lateral): nome da empresa, e-mail e descrição.
- **Publicação de vaga**: cargo, descrição, cidade, modalidade, tipo de contratação,
  competências exigidas e benefícios (opcional).
- **Minhas vagas** (empresa): lista as vagas publicadas, com opção de editar ou apagar cada uma.
- **Busca de vagas** (aluno): busca por cargo, cidade e competência. Todas as vagas ativas
  aparecem sempre — a busca filtra, mas a lista nunca esconde vagas por disponibilidade ou
  modalidade, só prioriza pela compatibilidade de competências (melhor match primeiro).
- **Candidatura**: o aluno clica em "Candidatar-se" e o sistema salva aluno + vaga + data
  (não deixa candidatar duas vezes à mesma vaga). Tem status (Pendente, Em análise, Aprovado,
  Recusado) que a empresa muda pela aba "Candidatos", e o aluno vê atualizado em "Minhas
  candidaturas" — de onde também pode desistir da candidatura.
  - Aba "Minhas candidaturas" (aluno): tudo que ele já se candidatou, com status e data.
  - Aba "Candidatos" (empresa): todas as candidaturas recebidas em qualquer vaga, com controle
    de status.
  - Aba "Ranking de candidatos" (empresa): ranking por vaga específica, com status de quem já
    se candidatou.
- **Ativar/desativar vaga**: na aba "Minhas vagas", a empresa liga/desliga cada vaga (vagas
  inativas não aparecem pro aluno nem aceitam novas candidaturas).
- **Favoritar vagas** (aluno): botão "Favoritar" em cada vaga, com aba própria "Favoritos".
- **Linha do tempo da candidatura** (aluno): dentro de "Minhas candidaturas", um expander mostra
  todo o histórico de mudanças de status com data.
- **Esqueci minha senha**: como o projeto não tem e-mail configurado, o token de redefinição
  aparece direto na tela (deixado explícito pro usuário) em vez de ser enviado por e-mail.
- **Dashboard**: aba própria pro aluno (candidaturas por status, favoritos, melhor
  compatibilidade encontrada) e pra empresa (vagas ativas/inativas, candidatos por status e
  por vaga, em gráfico de barras).
- **Paginação**: listas de vagas, candidaturas, candidatos e ranking são paginadas (5 por
  página) em vez de carregar tudo de uma vez.
- **Busca e filtro de candidatos** (empresa): busca por nome do aluno ou vaga, filtro por status.
- **Ordenar vagas** (aluno): por melhor compatibilidade (padrão) ou mais recentes.

- **Filtro por modalidade e tipo de contratação** (aluno): além da busca por cargo/cidade/
  competência, dá pra filtrar a lista de vagas por modalidade (Presencial/Híbrido/Remoto) e
  tipo de contratação (Estágio/CLT/Jovem Aprendiz/PJ).
- **Contato do candidato aprovado**: quando a empresa marca uma candidatura como "Aprovado",
  o e-mail e telefone do aluno aparecem na aba "Candidatos" (só nesse status, pra não misturar
  informação de contato com candidaturas ainda em aberto).

## Popular vagas de tecnologia (opcional)

Com o backend já rodando pelo menos uma vez (banco criado), dá pra popular 10 vagas de
tecnologia variadas (Full Stack, Back-end, Front-end, DevOps, Dados, ML, Suporte...) numa
empresa de demonstração:

```bash
cd backend
python seed_vagas_tech.py
```

Isso cria a empresa `techcorp@exemplo.com` / `techcorp123` (nome "TechCorp") se ela ainda não
existir, e publica as vagas. É idempotente — rodar de novo não duplica nada, só avisa que a
vaga já existe e pula.

## Como rodar localmente

### 1. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # edite se quiser usar Postgres ou ativar a IA
uvicorn app.main:app --reload
```

A API sobe em `http://localhost:8000`. Documentação interativa (Swagger) em
`http://localhost:8000/docs`.

### 2. Frontend

Em outro terminal:

```bash
cd frontend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Abre em `http://localhost:8501`.

> Use ambientes virtuais separados para backend e frontend — as duas pastas têm
> dependências que podem conflitar (ex: versões de `starlette`) se instaladas juntas.

### 3. Ativando o matching por IA (opcional)

No `backend/.env`, defina:

```
ANTHROPIC_API_KEY=sua-chave-aqui
```

Pegue sua chave em [console.anthropic.com](https://console.anthropic.com). Sem isso, o
sistema funciona normalmente no modo fuzzy.

## Fluxo de uso

1. Empresa cria conta → publica vaga com as competências exigidas.
2. Aluno cria conta → preenche curso e lista de competências.
3. Empresa acessa "Ranking de candidatos" na vaga → vê os alunos ordenados por
   compatibilidade, com o que cada um já tem e o que falta desenvolver.

## Possíveis próximos passos

- Deploy: backend no Render/Railway, frontend no Streamlit Community Cloud.
- Trocar SQLite por Postgres em produção (já é só mudar `DATABASE_URL`).
- Autocomplete de competências no frontend usando `/students/skills/all`.
- Notificar aluno quando surgir uma vaga com alta compatibilidade.
- Página pública de "vitrine" dos alunos para empresas parceiras do Senai.
