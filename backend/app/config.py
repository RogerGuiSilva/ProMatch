from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    environment: Literal["development", "testing", "production"] = "development"
    database_url: str = "sqlite:///./promatch.db"

    # Sem valor padrão de propósito: a API não sobe sem uma chave definida no .env.
    secret_key: str
    algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = 60 * 24

    # Origens permitidas no CORS (separadas por vírgula).
    cors_origins: str = "http://localhost:8501,http://127.0.0.1:8501"

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-6"

    demo_mode: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @field_validator("secret_key")
    @classmethod
    def _validar_secret_key(cls, v: str) -> str:
        if len(v) < 32 or v.lower().startswith("troque"):
            raise ValueError(
                "SECRET_KEY ausente ou fraca. Gere uma com: "
                'python -c "import secrets; print(secrets.token_hex(32))" '
                "e coloque no arquivo .env"
            )
        return v

    @model_validator(mode="after")
    def _validar_producao(self) -> "Settings":
        if self.environment == "production":
            if self.demo_mode:
                raise ValueError("DEMO_MODE não pode ficar ativo em ambiente de produção.")
            if "*" in self.cors_origins_list:
                raise ValueError("CORS_ORIGINS não pode conter '*' em ambiente de produção.")
        return self


settings = Settings()
