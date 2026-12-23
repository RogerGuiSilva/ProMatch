from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app import models, schemas, auth
from app.database import flush_unico, get_db
from app.constants import STATUS_CANDIDATURA_OPCOES

router = APIRouter(prefix="/candidaturas", tags=["candidaturas"])


def _to_out(candidatura: models.Application) -> schemas.ApplicationOut:
    job = candidatura.job
    aluno = candidatura.student
    return schemas.ApplicationOut(
        job_id=job.id, student_id=aluno.id,
        titulo_vaga=job.titulo, empresa=job.company.nome_empresa,
        cidade=job.cidade, modalidade=job.modalidade, tipo_contratacao=job.tipo_contratacao,
        nome_aluno=aluno.nome, curso_aluno=aluno.curso_senai,
        email=aluno.user.email, telefone=aluno.telefone,
        status=candidatura.status, criado_em=candidatura.criado_em,
    )


def _to_company_out(candidatura: models.Application) -> schemas.ApplicationCompanyOut:
    job = candidatura.job
    aluno = candidatura.student
    aprovado = candidatura.status == "Aprovado"
    return schemas.ApplicationCompanyOut(
        job_id=job.id, student_id=aluno.id,
        titulo_vaga=job.titulo, empresa=job.company.nome_empresa,
        cidade=job.cidade, modalidade=job.modalidade, tipo_contratacao=job.tipo_contratacao,
        nome_aluno=aluno.nome, curso_aluno=aluno.curso_senai,
        email=aluno.user.email if aprovado else None,
        telefone=aluno.telefone if aprovado else None,
        status=candidatura.status, criado_em=candidatura.criado_em,
    )


@router.post("/{job_id}", response_model=schemas.ApplicationOut, status_code=201)
def candidatar(
    job_id: int,
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    job = db.get(models.Job, job_id)
    if not job or not job.ativa:
        raise HTTPException(status_code=404, detail="Vaga não encontrada ou inativa.")

    aluno = user.student_profile
    candidatura = models.Application(job_id=job_id, student_id=aluno.id)
    db.add(candidatura)
    flush_unico(db, "Você já se candidatou a esta vaga.")
    db.add(models.ApplicationStatusHistory(application_id=candidatura.id, status="Pendente"))
    db.commit()
    db.refresh(candidatura)
    return _to_out(candidatura)


@router.delete("/{job_id}", status_code=204)
def cancelar_candidatura(
    job_id: int,
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    aluno = user.student_profile
    candidatura = (
        db.query(models.Application)
        .filter_by(job_id=job_id, student_id=aluno.id)
        .first()
    )
    if not candidatura:
        raise HTTPException(status_code=404, detail="Candidatura não encontrada.")
    db.delete(candidatura)
    db.commit()


@router.get("/minhas", response_model=list[schemas.ApplicationOut])
def minhas_candidaturas(
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    aluno = user.student_profile
    candidaturas = (
        db.query(models.Application)
        .options(
            joinedload(models.Application.job).joinedload(models.Job.company),
            joinedload(models.Application.student).joinedload(models.StudentProfile.user),
        )
        .filter_by(student_id=aluno.id)
        .all()
    )
    candidaturas.sort(key=lambda c: c.criado_em, reverse=True)
    return [_to_out(c) for c in candidaturas]


@router.get("/vaga/{job_id}", response_model=list[schemas.ApplicationCompanyOut])
def candidatos_da_vaga(
    job_id: int,
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    job = db.get(models.Job, job_id)
    if not job or job.company_id != user.company_profile.id:
        raise HTTPException(status_code=404, detail="Vaga não encontrada.")

    candidaturas = (
        db.query(models.Application)
        .options(
            joinedload(models.Application.job).joinedload(models.Job.company),
            joinedload(models.Application.student).joinedload(models.StudentProfile.user),
        )
        .filter_by(job_id=job_id)
        .all()
    )
    candidaturas.sort(key=lambda c: c.criado_em, reverse=True)
    return [_to_company_out(c) for c in candidaturas]


@router.get("/empresa", response_model=list[schemas.ApplicationCompanyOut])
def candidaturas_recebidas(
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    ids_vagas = [j.id for j in user.company_profile.jobs]
    if not ids_vagas:
        return []
    candidaturas = (
        db.query(models.Application)
        .options(
            joinedload(models.Application.job).joinedload(models.Job.company),
            joinedload(models.Application.student).joinedload(models.StudentProfile.user),
        )
        .filter(models.Application.job_id.in_(ids_vagas))
        .all()
    )
    candidaturas.sort(key=lambda c: c.criado_em, reverse=True)
    return [_to_company_out(c) for c in candidaturas]


@router.put("/{job_id}/{student_id}/status", response_model=schemas.ApplicationCompanyOut)
def atualizar_status(
    job_id: int,
    student_id: int,
    payload: schemas.ApplicationStatusUpdate,
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    if payload.status not in STATUS_CANDIDATURA_OPCOES:
        raise HTTPException(status_code=422, detail=f"Status inválido. Use um de: {STATUS_CANDIDATURA_OPCOES}")

    candidatura = (
        db.query(models.Application)
        .filter_by(job_id=job_id, student_id=student_id)
        .first()
    )
    if not candidatura or candidatura.job.company_id != user.company_profile.id:
        raise HTTPException(status_code=404, detail="Candidatura não encontrada.")

    candidatura.status = payload.status
    db.add(models.ApplicationStatusHistory(application_id=candidatura.id, status=payload.status))
    db.commit()
    db.refresh(candidatura)
    return _to_company_out(candidatura)


@router.get("/{job_id}/historico", response_model=list[schemas.ApplicationStatusHistoryOut])
def historico_status(
    job_id: int,
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    aluno = user.student_profile
    candidatura = db.query(models.Application).filter_by(job_id=job_id, student_id=aluno.id).first()
    if not candidatura:
        raise HTTPException(status_code=404, detail="Candidatura não encontrada.")

    historico = (
        db.query(models.ApplicationStatusHistory)
        .filter_by(application_id=candidatura.id)
        .order_by(models.ApplicationStatusHistory.criado_em)
        .all()
    )
    return historico
