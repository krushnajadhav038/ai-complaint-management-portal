from functools import lru_cache
from pathlib import Path
from typing import Literal

import httpx
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

STTProvider = Literal["local_whisper", "openai", "groq", "gemini"]
LLMProvider = Literal["local_nlp", "ollama", "openai", "groq", "gemini"]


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

    # Provider selection (defaults to 100% offline local mode — zero API keys needed)
    stt_provider: STTProvider = "local_whisper"
    llm_provider: LLMProvider = "local_nlp"

    # Local offline faster-whisper
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    # Local offline Ollama LLM (optional local open-source LLM server)
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "llama3.2:3b"

    # Cloud APIs (optional)
    openai_api_key: str = ""
    openai_stt_model: str = "whisper-1"
    openai_llm_model: str = "gpt-4o-mini"

    groq_api_key: str = ""
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_llm_model: str = "llama-3.3-70b-versatile"

    gemini_api_key: str = ""
    gemini_stt_model: str = "gemini-2.5-flash"
    gemini_llm_model: str = "gemini-2.5-flash"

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
        if self.stt_provider == "local_whisper":
            try:
                import faster_whisper  # noqa: F401

                return (
                    True,
                    f"local_whisper ({self.whisper_model_size}, {self.whisper_device}, offline)",
                )
            except ImportError as exc:
                return (
                    False,
                    f"faster-whisper import failed ({exc}). Run: pip install -r requirements-local-whisper.txt",
                )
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
        return False, f"Unknown STT provider: {self.stt_provider}"

    def is_llm_configured(self) -> tuple[bool, str]:
        if self.llm_provider == "local_nlp":
            return True, "local_nlp (offline built-in analyzer)"
        if self.llm_provider == "ollama":
            base = self.ollama_base_url.rstrip("/")
            health_url = base[:-3] if base.endswith("/v1") else base
            try:
                resp = httpx.get(f"{health_url}/api/tags", timeout=1.5)
                if resp.status_code == 200:
                    return True, f"ollama ({self.ollama_model}, offline)"
                return False, f"Ollama responded with HTTP {resp.status_code} at {health_url}"
            except Exception:
                return False, f"Ollama server is not reachable at {health_url}"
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
