from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

STTProvider = Literal["openai", "groq", "gemini", "local_whisper"]
LLMProvider = Literal["openai", "groq", "gemini"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "AI Complaint Management Portal API"
    environment: str = "development"
    debug: bool = False

    # Database (PostgreSQL via asyncpg by default)
    database_url: str = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/complaints_db"
    )

    # CORS
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Audio storage
    upload_dir: str = "uploads"
    max_upload_size_mb: int = 25

    # Provider selection
    stt_provider: STTProvider = "openai"
    llm_provider: LLMProvider = "openai"

    # OpenAI
    openai_api_key: str = ""
    openai_stt_model: str = "whisper-1"
    openai_llm_model: str = "gpt-4o-mini"

    # Groq (OpenAI-compatible)
    groq_api_key: str = ""
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_llm_model: str = "llama-3.3-70b-versatile"

    # Google Gemini
    gemini_api_key: str = ""
    gemini_stt_model: str = "gemini-2.5-flash"
    gemini_llm_model: str = "gemini-2.5-flash"

    # Local faster-whisper
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        # Normalize common hosted Postgres URLs to use asyncpg driver
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+asyncpg://", 1)
        if v.startswith("postgresql://") and "+asyncpg" not in v:
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    def is_stt_configured(self) -> tuple[bool, str]:
        if self.stt_provider == "openai":
            if self.openai_api_key.strip():
                return True, f"openai ({self.openai_stt_model})"
            return False, "OPENAI_API_KEY is not set"
        if self.stt_provider == "groq":
            if self.groq_api_key.strip():
                return True, f"groq ({self.groq_stt_model})"
            return False, "GROQ_API_KEY is not set"
        if self.stt_provider == "gemini":
            if self.gemini_api_key.strip():
                return True, f"gemini ({self.gemini_stt_model})"
            return False, "GEMINI_API_KEY is not set"
        if self.stt_provider == "local_whisper":
            try:
                import faster_whisper  # noqa: F401

                return True, f"local_whisper ({self.whisper_model_size})"
            except ImportError:
                return (
                    False,
                    "faster-whisper is not installed (install requirements-local-whisper.txt)",
                )
        return False, f"Unknown STT provider: {self.stt_provider}"

    def is_llm_configured(self) -> tuple[bool, str]:
        if self.llm_provider == "openai":
            if self.openai_api_key.strip():
                return True, f"openai ({self.openai_llm_model})"
            return False, "OPENAI_API_KEY is not set"
        if self.llm_provider == "groq":
            if self.groq_api_key.strip():
                return True, f"groq ({self.groq_llm_model})"
            return False, "GROQ_API_KEY is not set"
        if self.llm_provider == "gemini":
            if self.gemini_api_key.strip():
                return True, f"gemini ({self.gemini_llm_model})"
            return False, "GEMINI_API_KEY is not set"
        return False, f"Unknown LLM provider: {self.llm_provider}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
