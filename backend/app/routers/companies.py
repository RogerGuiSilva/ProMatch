from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas, auth
from app.database import get_db

router = APIRouter(prefix="/companies", tags=["companies"])


def _to_out(profile: models.CompanyProfile) -> schemas.CompanyProfileOut:
    return schemas.CompanyProfileOut(
        nome_empresa=profile.nome_empresa,
        email=profile.user.email,
        descricao=profile.descricao,
    )


@router.get("/me", response_model=schemas.CompanyProfileOut)
def get_my_company(
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
):
    return _to_out(user.company_profile)


@router.put("/me", response_model=schemas.CompanyProfileOut)
def update_my_company(
    payload: schemas.CompanyProfileUpdate,
    user: models.User = Depends(auth.require_role(models.RoleEnum.company)),
    db: Session = Depends(get_db),
):
    profile = user.company_profile
    if payload.nome_empresa is not None:
        profile.nome_empresa = payload.nome_empresa
    if payload.descricao is not None:
        profile.descricao = payload.descricao
    db.commit()
    db.refresh(profile)
    return _to_out(profile)
