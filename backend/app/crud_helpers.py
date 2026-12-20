from sqlalchemy.orm import Session

from app import models


def get_or_create_skill(db: Session, nome: str) -> models.Skill:
    nome_normalizado = nome.strip()
    skill = db.query(models.Skill).filter(models.Skill.nome.ilike(nome_normalizado)).first()
    if skill:
        return skill
    skill = models.Skill(nome=nome_normalizado)
    db.add(skill)
    db.flush()
    return skill
