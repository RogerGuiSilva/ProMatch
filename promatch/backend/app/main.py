from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app import models
from app.routers import auth_router, students, jobs, matching_router, applications, companies, favoritos, dashboards

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ProMatch API",
    description="Conecta competências de alunos formados a vagas de emprego, com matching semântico via IA.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
