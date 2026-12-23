from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.database import tipo_integridade


def normalizar_competencias(competencias: list[str]) -> list[str]:
    """Remove itens vazios e duplicados (strip + casefold), preservando a primeira ocorrência."""
    resultado: list[str] = []
    vistos: set[str] = set()
    for item in competencias:
        limpo = item.strip()
        if not limpo:
            continue
        chave = limpo.casefold()
        if chave in vistos:
            continue
        vistos.add(chave)
        resultado.append(limpo)
    return resultado


def get_or_create_skill(db: Session, nome: str) -> models.Skill:
    nome_normalizado = nome.strip()
    # Comparação exata sem curingas (%, _). Observação: lower() no SQLite só trata ASCII.
    chave = nome_normalizado.lower()
    skill = (
        db.query(models.Skill)
        .filter(func.lower(func.trim(models.Skill.nome)) == chave)
        .first()
    )
    if skill:
        return skill
    skill = models.Skill(nome=nome_normalizado)
    try:
        with db.begin_nested():
            db.add(skill)
            db.flush()
        return skill
    except IntegrityError as exc:
        # begin_nested também pode falhar no flush de alterações anteriores.
        if not db.is_active or tipo_integridade(exc) not in {"unique", "unknown"}:
            raise
        skill = (
            db.query(models.Skill)
            .filter(func.lower(func.trim(models.Skill.nome)) == chave)
            .first()
        )
        if skill:
            return skill
        raise
