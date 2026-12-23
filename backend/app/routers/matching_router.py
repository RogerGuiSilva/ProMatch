import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import ai_matching, models, schemas, auth
from app.config import settings
from app.database import get_db
from app.routers.students import _str_para_lista

router = APIRouter(prefix="/matching", tags=["matching"])


def _modo_efetivo() -> str:
    return "ia" if settings.anthropic_api_key else "fuzzy"


def _inputs_hash(competencias_aluno: list[str], competencias_vaga: list[str]) -> str:
    payload = json.dumps(
        {
            "aluno": sorted(competencias_aluno),
            "vaga": sorted(competencias_vaga),
            "modo": _modo_efetivo(),
            "modelo": settings.anthropic_model,
            "prompt_version": ai_matching.PROMPT_VERSION,
            "fuzzy_algo_version": ai_matching.FUZZY_ALGO_VERSION,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _obter_ou_calcular(
    db: Session, job: models.Job, aluno: models.StudentProfile, force_refresh: bool
) -> dict:
    competencias_vaga = [js.skill.nome for js in job.required_skills]
    competencias_aluno = [s.skill.nome for s in aluno.skills]
    chave = _inputs_hash(competencias_aluno, competencias_vaga)
    ia_ativa = bool(settings.anthropic_api_key)

    cache = db.query(models.MatchCache).filter_by(job_id=job.id, student_id=aluno.id).first()

    # Recalcula uma vez se IA estiver configurada e o cache atual for fuzzy.
    cache_valido = (
        cache is not None
        and cache.inputs_hash == chave
        and not force_refresh
        and not (ia_ativa and cache.method == "fuzzy")
    )
    if cache_valido:
        detalhes = json.loads(cache.details_json)
        return {
            "score": cache.score, "method": cache.method,
            "comuns": detalhes["comuns"], "faltantes": detalhes["faltantes"],
            "justificativa": detalhes.get("justificativa"),
        }

    outcome = ai_matching.calcular_matching(competencias_aluno, competencias_vaga)
    detalhes_json = json.dumps(
        {"comuns": outcome.comuns, "faltantes": outcome.faltantes, "justificativa": outcome.justificativa},
        ensure_ascii=False,
    )
    if cache:
        cache.score, cache.method = outcome.score, outcome.method
        cache.details_json, cache.inputs_hash = detalhes_json, chave
    else:
        db.add(models.MatchCache(
            job_id=job.id, student_id=aluno.id, score=outcome.score,
            method=outcome.method, details_json=detalhes_json, inputs_hash=chave,
        ))
    db.commit()

    return {
        "score": outcome.score, "method": outcome.method,
        "comuns": outcome.comuns, "faltantes": outcome.faltantes,
        "justificativa": outcome.justificativa,
    }


@router.get("/{job_id}", response_model=list[schemas.MatchResultOut])
def rank_candidates(
    job_id: int,
    force_refresh: bool = Query(False, description="Ignora o cache e recalcula"),
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    job = db.get(models.Job, job_id)
    if not job or job.company_id != user.company_profile.id:
        raise HTTPException(status_code=404, detail="Vaga não encontrada.")

    resultados = []
    for aluno in db.query(models.StudentProfile).all():
        r = _obter_ou_calcular(db, job, aluno, force_refresh)
        resultados.append(schemas.MatchResultOut(
            student_id=aluno.id, nome=aluno.nome, curso_senai=aluno.curso_senai,
            score=r["score"], method=r["method"],
            competencias_em_comum=r["comuns"], competencias_faltantes=r["faltantes"],
            justificativa=r["justificativa"],
        ))

    resultados.sort(key=lambda r: r.score, reverse=True)
    return resultados


@router.get("/aluno/vagas-recomendadas", response_model=list[schemas.JobMatchOut])
def vagas_recomendadas(
    force_refresh: bool = Query(False, description="Ignora o cache e recalcula"),
    cargo: str | None = Query(None, description="Filtra por título da vaga (busca parcial)"),
    cidade: str | None = Query(None, description="Filtra por cidade (busca parcial)"),
    competencia: str | None = Query(None, description="Filtra por competência exigida (busca parcial)"),
    modalidade: str | None = Query(None, description="Filtra por modalidade"),
    tipo_contratacao: str | None = Query(None, description="Filtra por tipo de contratação"),
    user: models.User = Depends(auth.require_role(models.RoleEnum.student)),
    db: Session = Depends(get_db),
):
    aluno = user.student_profile

    ids_ja_candidatado = {
        c.job_id for c in db.query(models.Application).filter_by(student_id=aluno.id).all()
    }
    ids_favoritados = {
        f.job_id for f in db.query(models.Favorite).filter_by(student_id=aluno.id).all()
    }

    query = db.query(models.Job).filter(models.Job.ativa == True)
    if cargo:
        query = query.filter(models.Job.titulo.ilike(f"%{cargo}%"))
    if cidade:
        query = query.filter(models.Job.cidade.ilike(f"%{cidade}%"))
    if modalidade:
        query = query.filter(models.Job.modalidade == modalidade)
    if tipo_contratacao:
        query = query.filter(models.Job.tipo_contratacao == tipo_contratacao)
    jobs = query.all()

    if competencia:
        termo = competencia.lower()
        jobs = [j for j in jobs if any(termo in js.skill.nome.lower() for js in j.required_skills)]

    resultados = []
    for job in jobs:
        r = _obter_ou_calcular(db, job, aluno, force_refresh)
        resultados.append(schemas.JobMatchOut(
            job_id=job.id, titulo=job.titulo, empresa=job.company.nome_empresa,
            descricao=job.descricao, cidade=job.cidade, modalidade=job.modalidade,
            tipo_contratacao=job.tipo_contratacao, beneficios=job.beneficios,
            created_at=job.created_at,
            score=r["score"], method=r["method"],
            competencias_em_comum=r["comuns"], competencias_faltantes=r["faltantes"],
            justificativa=r["justificativa"], ja_candidatado=job.id in ids_ja_candidatado,
            favorito=job.id in ids_favoritados,
        ))

    resultados.sort(key=lambda r: r.score, reverse=True)
    return resultados
