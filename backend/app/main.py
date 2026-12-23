import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import Base, engine
from app import models  # noqa: F401
from app.routers import (
    applications,
    auth_router,
    companies,
    dashboards,
    favoritos,
    jobs,
    matching_router,
    students,
)

logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ProMatch API",
    description="Conecta competências de alunos formados a vagas de emprego, com matching local e IA opcional.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


_MENSAGENS_VALIDACAO = {
    "missing": "Campo obrigatório.",
    "json_invalid": "JSON inválido.",
    "enum": "Opção inválida.",
    "string_type": "Informe um texto.",
    "string_too_short": "Texto muito curto.",
    "list_type": "Informe uma lista.",
    "int_parsing": "Informe um número inteiro.",
}


def _sanitizar_erros_validacao(errors: list[dict]) -> list[dict]:
    # input pode conter o corpo inteiro; msg e ctx podem repetir valores ou exceções.
    # Nos schemas de entrada, loc identifica a origem, campos e índices de listas.
    return [
        {
            "loc": err["loc"],
            "type": err["type"],
            "msg": _MENSAGENS_VALIDACAO.get(err["type"], "Valor inválido."),
        }
        for err in errors
    ]


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": _sanitizar_erros_validacao(exc.errors())},
    )


@app.middleware("http")
async def tratar_erro_interno(request: Request, call_next):
    # O handler global de 500 do Starlette relança a exceção para o servidor,
    # que pode registrar a mensagem original, inclusive parâmetros de SQL.
    try:
        return await call_next(request)
    except Exception as exc:
        rota = getattr(request.scope.get("route"), "path", "desconhecida")
        logger.error("Erro interno em %s (%s)", rota, type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "Erro interno do servidor."},
    )


app.include_router(auth_router.router)
app.include_router(students.router)
app.include_router(jobs.router)
app.include_router(matching_router.router)
app.include_router(applications.router)
app.include_router(companies.router)
app.include_router(favoritos.router)
app.include_router(dashboards.router)


@app.get("/", tags=["health"])
def health_check():
    return {"status": "ok", "app": "ProMatch API"}
