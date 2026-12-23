import logging
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app import models, schemas, auth
from app.config import settings
from app.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

RESET_TOKEN_VALIDADE_MINUTOS = 30


@router.post("/register", response_model=schemas.Token, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.UserRegister, db: Session = Depends(get_db)):
    if db.query(models.User).filter(models.User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="E-mail já cadastrado.")

    user = models.User(
        email=payload.email,
        hashed_password=auth.hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.flush()

    if payload.role == models.RoleEnum.student:
        db.add(models.StudentProfile(user_id=user.id, nome=payload.nome))
    else:
        db.add(models.CompanyProfile(user_id=user.id, nome_empresa=payload.nome))

    db.commit()

    token = auth.create_access_token({"sub": str(user.id), "role": user.role.value})
    return schemas.Token(access_token=token, role=user.role)


@router.post("/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="E-mail ou senha inválidos.")

    token = auth.create_access_token({"sub": str(user.id), "role": user.role.value})
    return schemas.Token(access_token=token, role=user.role)


@router.post("/esqueci-senha", response_model=schemas.ForgotPasswordResponse)
def esqueci_senha(payload: schemas.ForgotPasswordRequest, db: Session = Depends(get_db)):
    mensagem_generica = "Se este e-mail estiver cadastrado, um link de redefinição foi gerado."
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if not user:
        return schemas.ForgotPasswordResponse(mensagem=mensagem_generica, token=None)

    token = secrets.token_urlsafe(24)
    reset = models.PasswordResetToken(
        user_id=user.id, token=token,
        expira_em=datetime.utcnow() + timedelta(minutes=RESET_TOKEN_VALIDADE_MINUTOS),
    )
    db.add(reset)
    db.commit()
    if settings.demo_mode:
        logger.warning(
            "DEMO_MODE está ativo: retornando token de redefinição de senha na resposta da API."
        )
        return schemas.ForgotPasswordResponse(mensagem=mensagem_generica, token=token)
    return schemas.ForgotPasswordResponse(mensagem=mensagem_generica, token=None)


@router.post("/redefinir-senha")
def redefinir_senha(payload: schemas.ResetPasswordRequest, db: Session = Depends(get_db)):
    reset = db.query(models.PasswordResetToken).filter_by(token=payload.token).first()
    if not reset or reset.usado or reset.expira_em < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Token inválido ou expirado.")

    user = db.get(models.User, reset.user_id)
    user.hashed_password = auth.hash_password(payload.nova_senha)
    reset.usado = True
    db.commit()
    return {"mensagem": "Senha redefinida com sucesso."}
