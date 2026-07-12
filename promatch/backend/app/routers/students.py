from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas, auth
from app.database import get_db
from app.crud_helpers import get_or_create_skill

router = APIRouter(prefix="/students", tags=["students"])


def _lista_para_str(valores: list[str]) -> str:
    return ",".join(v.strip() for v in valores if v.strip())


def _str_para_lista(valor: str) -> list[str]:
    return [v for v in valor.split(",") if v]


def _to_out(profile: models.StudentProfile) -> schemas.StudentProfileOut:
    return schemas.StudentProfileOut(
        id=profile.id,
        nome=profile.nome,
        email=profile.user.email,
        curso_senai=profile.curso_senai,
        bio=profile.bio,
        cidade=profile.cidade,
        telefone=profile.telefone,
        disponibilidade=_str_para_lista(profile.disponibilidade),
        modalidade_preferida=_str_para_lista(profile.modalidade_preferida),
        competencias=[s.skill.nome for s in profile.skills],
    )


@router.get("/me", response_model=schemas.StudentProfileOut)
def get_my_profile(
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    return _to_out(user.student_profile)


@router.put("/me", response_model=schemas.StudentProfileOut)
def update_my_profile(
    payload: schemas.StudentProfileUpdate,
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    profile = user.student_profile
    if payload.nome is not None:
        profile.nome = payload.nome
    if payload.curso_senai is not None:
        profile.curso_senai = payload.curso_senai
    if payload.bio is not None:
        profile.bio = payload.bio
    if payload.cidade is not None:
        profile.cidade = payload.cidade
    if payload.telefone is not None:
        profile.telefone = payload.telefone
    if payload.disponibilidade is not None:
        profile.disponibilidade = _lista_para_str(payload.disponibilidade)
    if payload.modalidade_preferida is not None:
        profile.modalidade_preferida = _lista_para_str(payload.modalidade_preferida)

    if payload.competencias is not None:
        for vinculo in list(profile.skills):
            db.delete(vinculo)
        db.flush()
        for nome_skill in payload.competencias:
            skill = get_or_create_skill(db, nome_skill)
            db.add(models.StudentSkill(student_id=profile.id, skill_id=skill.id))

    db.commit()
    db.refresh(profile)
    return _to_out(profile)


@router.get("", response_model=list[schemas.StudentProfileOut])
def list_students(db: Session = Depends(get_db)):
    profiles = db.query(models.StudentProfile).all()
    return [_to_out(p) for p in profiles]


@router.get("/skills/all", response_model=list[schemas.SkillOut])
def list_all_skills(db: Session = Depends(get_db)):
    return db.query(models.Skill).order_by(models.Skill.nome).all()
