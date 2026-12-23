from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./promatch.db"

    # Sem valor padrão de propósito: a API não sobe sem uma chave definida no .env.
    secret_key: str
    algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = 60 * 24

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-6"

    demo_mode: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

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


settings = Settings()
