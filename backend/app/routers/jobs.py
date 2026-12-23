from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import models, schemas, auth
from app.database import get_db
from app.crud_helpers import get_or_create_skill, normalizar_competencias

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _to_out(job: models.Job) -> schemas.JobOut:
    return schemas.JobOut(
        id=job.id,
        titulo=job.titulo,
        descricao=job.descricao,
        cidade=job.cidade,
        modalidade=job.modalidade,
        tipo_contratacao=job.tipo_contratacao,
        beneficios=job.beneficios,
        ativa=job.ativa,
        empresa=job.company.nome_empresa,
        competencias_requeridas=[js.skill.nome for js in job.required_skills],
        created_at=job.created_at,
    )


@router.post("", response_model=schemas.JobOut, status_code=201)
def create_job(
    payload: schemas.JobCreate,
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    job = models.Job(
        company_id=user.company_profile.id,
        titulo=payload.titulo,
        descricao=payload.descricao,
        cidade=payload.cidade,
        modalidade=payload.modalidade,
        tipo_contratacao=payload.tipo_contratacao,
        beneficios=payload.beneficios,
    )
    db.add(job)
    db.flush()

    for nome_skill in normalizar_competencias(payload.competencias_requeridas):
        skill = get_or_create_skill(db, nome_skill)
        db.add(models.JobSkill(job_id=job.id, skill_id=skill.id))

    db.commit()
    db.refresh(job)
    return _to_out(job)


@router.get("", response_model=list[schemas.JobOut])
def list_jobs(
    cargo: str | None = Query(None, description="Filtra por título da vaga (busca parcial)"),
    cidade: str | None = Query(None, description="Filtra por cidade (busca parcial)"),
    competencia: str | None = Query(None, description="Filtra por competência exigida (busca parcial)"),
    db: Session = Depends(get_db),
):
    query = db.query(models.Job).filter(models.Job.ativa == True)
    if cargo:
        query = query.filter(models.Job.titulo.ilike(f"%{cargo}%"))
    if cidade:
        query = query.filter(models.Job.cidade.ilike(f"%{cidade}%"))

    jobs = query.all()
    if competencia:
        termo = competencia.lower()
        jobs = [
            j for j in jobs
            if any(termo in js.skill.nome.lower() for js in j.required_skills)
        ]
    return [_to_out(j) for j in jobs]


@router.get("/minhas", response_model=list[schemas.JobOut])
def list_my_jobs(
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(models.Job)
        .filter(models.Job.company_id == user.company_profile.id)
        .all()
    )
    return [_to_out(j) for j in jobs]


@router.get("/{job_id}", response_model=schemas.JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(models.Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Vaga não encontrada.")
    return _to_out(job)


@router.put("/{job_id}", response_model=schemas.JobOut)
def update_job(
    job_id: int,
    payload: schemas.JobUpdate,
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    job = db.get(models.Job, job_id)
    if not job or job.company_id != user.company_profile.id:
        raise HTTPException(status_code=404, detail="Vaga não encontrada.")

    for campo in ("titulo", "descricao", "cidade", "modalidade", "tipo_contratacao", "beneficios", "ativa"):
        valor = getattr(payload, campo)
        if valor is not None:
            setattr(job, campo, valor)

    if payload.competencias_requeridas is not None:
        for vinculo in list(job.required_skills):
            db.delete(vinculo)
        db.flush()
        for nome_skill in normalizar_competencias(payload.competencias_requeridas):
            skill = get_or_create_skill(db, nome_skill)
            db.add(models.JobSkill(job_id=job.id, skill_id=skill.id))

    db.commit()
    db.refresh(job)
    return _to_out(job)


@router.delete("/{job_id}", status_code=204)
def delete_job(
    job_id: int,
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    job = db.get(models.Job, job_id)
    if not job or job.company_id != user.company_profile.id:
        raise HTTPException(status_code=404, detail="Vaga não encontrada.")

    for candidatura in db.query(models.Application).filter_by(job_id=job_id).all():
        db.delete(candidatura)
    db.query(models.MatchCache).filter_by(job_id=job_id).delete()
    db.query(models.Favorite).filter_by(job_id=job_id).delete()
    db.delete(job)
    db.commit()
