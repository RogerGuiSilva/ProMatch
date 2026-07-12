from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas, auth
from app.database import get_db
from app.constants import STATUS_CANDIDATURA_OPCOES

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/aluno", response_model=schemas.DashboardAlunoOut)
def dashboard_aluno(
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    aluno = user.student_profile
    candidaturas = db.query(models.Application).filter_by(student_id=aluno.id).all()

    por_status = {status: 0 for status in STATUS_CANDIDATURA_OPCOES}
    for c in candidaturas:
        por_status[c.status] = por_status.get(c.status, 0) + 1

    total_favoritos = db.query(models.Favorite).filter_by(student_id=aluno.id).count()

    melhor = None
    caches = db.query(models.MatchCache).filter_by(student_id=aluno.id).all()
    if caches:
        melhor = max(c.score for c in caches)

    return schemas.DashboardAlunoOut(
        total_candidaturas=len(candidaturas), por_status=por_status,
        total_favoritos=total_favoritos, melhor_compatibilidade=melhor,
    )


@router.get("/empresa", response_model=schemas.DashboardEmpresaOut)
def dashboard_empresa(
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    vagas = user.company_profile.jobs
    ids_vagas = [v.id for v in vagas]

    candidaturas = (
        db.query(models.Application).filter(models.Application.job_id.in_(ids_vagas)).all()
        if ids_vagas else []
    )

    por_status = {status: 0 for status in STATUS_CANDIDATURA_OPCOES}
    candidatos_por_vaga: dict[str, int] = {}
    for c in candidaturas:
        por_status[c.status] = por_status.get(c.status, 0) + 1
        titulo = c.job.titulo
        candidatos_por_vaga[titulo] = candidatos_por_vaga.get(titulo, 0) + 1

    return schemas.DashboardEmpresaOut(
        total_vagas=len(vagas),
        vagas_ativas=sum(1 for v in vagas if v.ativa),
        vagas_inativas=sum(1 for v in vagas if not v.ativa),
        total_candidatos=len(candidaturas),
        por_status=por_status,
        candidatos_por_vaga=candidatos_por_vaga,
    )
