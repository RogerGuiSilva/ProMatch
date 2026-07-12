import json
import re
import unicodedata
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from app.config import settings

FUZZY_MATCH_THRESHOLD = 82

_DESCRITORES = {
    "linguagem", "language", "languages", "programacao", "programming", "program",
    "de", "da", "do", "das", "dos", "em", "no", "na", "com", "para", "e", "ou",
    "avancado", "avancada", "avancados", "avancadas", "basico", "basica",
    "intermediario", "intermediaria", "curso", "certificacao", "certificado",
    "conhecimento", "conhecimentos", "habilidade", "habilidades", "nivel",
    "skill", "skills", "tool", "tools", "ferramenta", "ferramentas",
    "software", "sistema", "pacote", "dominio", "experiencia",
}


def _tokenizar(texto: str) -> list[str]:
    sem_acento = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    sem_pontuacao = re.sub(r"[^a-z0-9 ]", " ", sem_acento)
    return [t for t in sem_pontuacao.split() if t]


def _nucleo(texto: str) -> list[str]:
    tokens = _tokenizar(texto)
    restantes = [t for t in tokens if t not in _DESCRITORES]
    return restantes if restantes else tokens


def _similaridade(a: str, b: str) -> float:
    nucleo_a_tokens, nucleo_b_tokens = _nucleo(a), _nucleo(b)
    nucleo_a, nucleo_b = " ".join(nucleo_a_tokens), " ".join(nucleo_b_tokens)

    if set(nucleo_a_tokens) == set(nucleo_b_tokens):
        return 100.0

    candidatos = [
        fuzz.token_set_ratio(nucleo_a, nucleo_b),
        fuzz.token_sort_ratio(a, b),
    ]

    if min(len(nucleo_a), len(nucleo_b)) >= 4:
        candidatos.append(fuzz.partial_ratio(nucleo_a, nucleo_b))

    return max(candidatos)


@dataclass
class MatchOutcome:
    score: float
    method: str
    comuns: list[str] = field(default_factory=list)
    faltantes: list[str] = field(default_factory=list)
    justificativa: str | None = None


def _match_fuzzy(competencias_aluno: list[str], competencias_vaga: list[str]) -> MatchOutcome:
    if not competencias_vaga:
        return MatchOutcome(score=100.0, method="fuzzy", justificativa="Vaga sem requisitos.")

    comuns, faltantes = [], []
    for exigida in competencias_vaga:
        melhor = max(
            (_similaridade(exigida, do_aluno) for do_aluno in competencias_aluno),
            default=0,
        )
        (comuns if melhor >= FUZZY_MATCH_THRESHOLD else faltantes).append(exigida)

    score = (len(comuns) / len(competencias_vaga)) * 100
    return MatchOutcome(
        score=round(score, 1),
        method="fuzzy",
        comuns=comuns,
        faltantes=faltantes,
        justificativa=None,
    )


def _match_ia(competencias_aluno: list[str], competencias_vaga: list[str]) -> MatchOutcome:
    from anthropic import Anthropic

    client = Anthropic(api_key=settings.anthropic_api_key)

    prompt = f"""Você é um motor de matching de competências profissionais.



{json.dumps(competencias_aluno, ensure_ascii=False)}
 {json.dumps(competencias_vaga, ensure_ascii=False)}


{{
  "score": <número de 0 a 100, percentual das competências da vaga cobertas>,
  "comuns": [<competências da vaga que o candidato cobre, use o texto exato da vaga>],
  "faltantes": [<competências da vaga que o candidato não cobre>],
  "justificativa": "<1 frase curta explicando o principal motivo do score>"
}}"""

    response = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )
    texto = "".join(block.text for block in response.content if block.type == "text")
    texto = texto.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    dados = json.loads(texto)

    return MatchOutcome(
        score=round(float(dados["score"]), 1),
        method="ia",
        comuns=dados.get("comuns", []),
        faltantes=dados.get("faltantes", []),
        justificativa=dados.get("justificativa"),
    )


def calcular_matching(
    competencias_aluno: list[str], competencias_vaga: list[str]
) -> MatchOutcome:
    if settings.anthropic_api_key:
        try:
            return _match_ia(competencias_aluno, competencias_vaga)
        except Exception:
            pass
    return _match_fuzzy(competencias_aluno, competencias_vaga)
