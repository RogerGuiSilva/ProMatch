from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas, auth
from app.database import get_db, tipo_integridade

router = APIRouter(prefix="/favoritos", tags=["favoritos"])


@router.post("/{job_id}", status_code=201)
def favoritar(
    job_id: int,
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    job = db.get(models.Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Vaga não encontrada.")

    aluno = user.student_profile
    db.add(models.Favorite(job_id=job_id, student_id=aluno.id))
    try:
        db.commit()
    except IntegrityError as exc:
        if tipo_integridade(exc) != "unique":
            raise
        db.rollback()
        return {"mensagem": "Já estava favoritada."}
    return {"mensagem": "Vaga favoritada."}


@router.delete("/{job_id}", status_code=204)
def desfavoritar(
    job_id: int,
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    aluno = user.student_profile
    favorito = db.query(models.Favorite).filter_by(job_id=job_id, student_id=aluno.id).first()
    if favorito:
        db.delete(favorito)
        db.commit()


@router.get("/minhas", response_model=list[schemas.FavoriteOut])
def minhas_favoritas(
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    aluno = user.student_profile
    favoritos = db.query(models.Favorite).filter_by(student_id=aluno.id).all()
    favoritos.sort(key=lambda f: f.criado_em, reverse=True)
    return [
        schemas.FavoriteOut(
            job_id=f.job_id, titulo=f.job.titulo, empresa=f.job.company.nome_empresa,
            cidade=f.job.cidade, modalidade=f.job.modalidade, criado_em=f.criado_em,
        )
        for f in favoritos
    ]
