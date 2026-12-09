from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "DocuDetect AI"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Security & JWT
    SECRET_KEY: str = "dev-insecure-change-me-at-least-32-bytes-long"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    MAX_UPLOAD_MB: int = 25
    DEFAULT_RETENTION_HOURS: int = 72

    # Database (PostgreSQL in production/Docker; SQLite fallback in local dev)
    DATABASE_URL: str = "sqlite:///./docudetect.db"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,https://satyamkori.github.io"

    # Directories
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    UPLOAD_DIR: Path = Path("./storage/uploads")
    REPORT_DIR: Path = Path("./storage/reports")
    MODEL_DIR: Path = Path("./models")
    RAG_INDEX_DIR: Path = Path("./storage/rag_index")
    RAG_CORPUS_DIR: Path = Path(__file__).resolve().parent.parent.parent / "rag_corpus"

    # OCR
    OCR_ENGINE: str = "auto"  # auto | tesseract | paddleocr | none

    # LLM / RAG
    LLM_PROVIDER: str = "gemini"  # gemini | openai | ollama | none
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024

    def ensure_directories(self) -> None:
        for path in (self.UPLOAD_DIR, self.REPORT_DIR, self.MODEL_DIR, self.RAG_INDEX_DIR):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
