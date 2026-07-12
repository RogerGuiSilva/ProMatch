from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

from app.models import RoleEnum



class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    role: RoleEnum
    nome: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: RoleEnum


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    mensagem: str
    token: str | None = None


class ResetPasswordRequest(BaseModel):
    token: str
    nova_senha: str = Field(min_length=6)



class SkillOut(BaseModel):
    id: int
    nome: str

    class Config:
        from_attributes = True



class StudentProfileUpdate(BaseModel):
    nome: str | None = None
    curso_senai: str | None = None
    bio: str | None = None
    cidade: str | None = None
    telefone: str | None = None
    disponibilidade: list[str] | None = None
    modalidade_preferida: list[str] | None = None
    competencias: list[str] | None = None


class StudentProfileOut(BaseModel):
    id: int
    nome: str
    email: str
    curso_senai: str
    bio: str
    cidade: str
    telefone: str
    disponibilidade: list[str]
    modalidade_preferida: list[str]
    competencias: list[str]

    class Config:
        from_attributes = True



class CompanyProfileUpdate(BaseModel):
    nome_empresa: str | None = None
    descricao: str | None = None


class JobCreate(BaseModel):
    titulo: str
    descricao: str = ""
    cidade: str = ""
    modalidade: str = "Presencial"
    tipo_contratacao: str = "CLT"
    beneficios: str = ""
    competencias_requeridas: list[str]


class JobUpdate(BaseModel):
    titulo: str | None = None
    descricao: str | None = None
    cidade: str | None = None
    modalidade: str | None = None
    tipo_contratacao: str | None = None
    beneficios: str | None = None
    ativa: bool | None = None
    competencias_requeridas: list[str] | None = None


class JobOut(BaseModel):
    id: int
    titulo: str
    descricao: str
    cidade: str
    modalidade: str
    tipo_contratacao: str
    beneficios: str
    ativa: bool
    empresa: str
    competencias_requeridas: list[str]
    created_at: datetime

    class Config:
        from_attributes = True


class CompanyProfileOut(BaseModel):
    nome_empresa: str
    email: str
    descricao: str

    class Config:
        from_attributes = True



class ApplicationOut(BaseModel):
    job_id: int
    student_id: int
    titulo_vaga: str
    empresa: str
    cidade: str
    modalidade: str
    tipo_contratacao: str
    nome_aluno: str
    curso_aluno: str
    email: str
    telefone: str
    status: str
    criado_em: datetime

    class Config:
        from_attributes = True


class ApplicationStatusUpdate(BaseModel):
    status: str


class ApplicationStatusHistoryOut(BaseModel):
    status: str
    criado_em: datetime

    class Config:
        from_attributes = True



class FavoriteOut(BaseModel):
    job_id: int
    titulo: str
    empresa: str
    cidade: str
    modalidade: str
    criado_em: datetime

    class Config:
        from_attributes = True



class DashboardAlunoOut(BaseModel):
    total_candidaturas: int
    por_status: dict[str, int]
    total_favoritos: int
    melhor_compatibilidade: float | None = None


class DashboardEmpresaOut(BaseModel):
    total_vagas: int
    vagas_ativas: int
    vagas_inativas: int
    total_candidatos: int
    por_status: dict[str, int]
    candidatos_por_vaga: dict[str, int]



class MatchResultOut(BaseModel):
    student_id: int
    nome: str
    curso_senai: str
    score: float
    method: str
    competencias_em_comum: list[str]
    competencias_faltantes: list[str]
    justificativa: str | None = None


class JobMatchOut(BaseModel):
    job_id: int
    titulo: str
    empresa: str
    descricao: str
    cidade: str
    modalidade: str
    tipo_contratacao: str
    beneficios: str
    created_at: datetime
    score: float
    method: str
    competencias_em_comum: list[str]
    competencias_faltantes: list[str]
    justificativa: str | None = None
    ja_candidatado: bool = False
    favorito: bool = False
