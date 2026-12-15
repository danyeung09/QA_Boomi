from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    fernet_key: str = ""
    database_url: str = "sqlite:///./qa_boomi.db"
    cors_origins: str = "http://localhost:5173"
    app_password: str = ""

    @field_validator("app_password")
    @classmethod
    def _check_app_password(cls, value: str) -> str:
        if not value:
            return value
        if len(value) < 12:
            raise ValueError("must be at least 12 characters")
        if not (value.isascii() and value.isprintable() and value == value.strip()):
            raise ValueError("must be plain ASCII with no leading or trailing spaces")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
