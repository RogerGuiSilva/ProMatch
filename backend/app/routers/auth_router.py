import logging
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import models, schemas, auth
from app.config import settings
from app.database import flush_unico, get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

RESET_TOKEN_VALIDADE_MINUTOS = 30


@router.post("/register", response_model=schemas.Token, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.UserRegister, db: Session = Depends(get_db)):
    user = models.User(
        email=payload.email,
        hashed_password=auth.hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    flush_unico(db, "E-mail já cadastrado.")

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
    mensagem_generica = "Se o e-mail estiver cadastrado, a solicitação de redefinição será processada."
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if not user:
        return schemas.ForgotPasswordResponse(mensagem=mensagem_generica, token=None)

    token = secrets.token_urlsafe(24)
    reset = models.PasswordResetToken(
        user_id=user.id, token=token,
        expira_em=datetime.utcnow() + timedelta(minutes=RESET_TOKEN_VALIDADE_MINUTOS),
    )
    db.add(reset)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.error("Não foi possível salvar a solicitação de redefinição.")
        return schemas.ForgotPasswordResponse(mensagem=mensagem_generica, token=None)
    if settings.demo_mode:
        logger.warning(
            "DEMO_MODE está ativo: retornando token de redefinição de senha na resposta da API."
        )
        return schemas.ForgotPasswordResponse(mensagem=mensagem_generica, token=token)
    return schemas.ForgotPasswordResponse(mensagem=mensagem_generica, token=None)


@router.post("/redefinir-senha")
def redefinir_senha(payload: schemas.ResetPasswordRequest, db: Session = Depends(get_db)):
    tokens = db.query(models.PasswordResetToken).filter_by(usado=False)
    alvo = tokens.filter_by(token=payload.token)
    user_id = alvo.with_entities(models.PasswordResetToken.user_id).filter(
        models.PasswordResetToken.expira_em > datetime.utcnow()
    ).scalar()
    if user_id is None:
        raise HTTPException(status_code=400, detail="Token inválido ou expirado.")

    senha = auth.hash_password(payload.nova_senha)
    try:
        # A própria escrita decide qual requisição pode consumir o token.
        consumidos = alvo.filter_by(user_id=user_id).filter(
            models.PasswordResetToken.expira_em > datetime.utcnow()
        ).update({"usado": True}, synchronize_session=False)
        if consumidos != 1:
            raise HTTPException(status_code=400, detail="Token inválido ou expirado.")
        tokens.filter_by(user_id=user_id).update({"usado": True}, synchronize_session=False)
        db.get(models.User, user_id).hashed_password = senha
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(500, "Não foi possível redefinir a senha.") from None
    return {"mensagem": "Senha redefinida com sucesso."}
