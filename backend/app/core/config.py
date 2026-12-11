from typing import List, Union
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings loaded from environment or .env file."""

    APP_NAME: str = "ResearchMate AI"
    ENVIRONMENT: str = "development"
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    
    # Allowed CORS Origins for Frontend
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]

    # File Upload Restrictions
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: List[str] = [".pdf"]
    UPLOAD_DIR: str = "uploads"

    # RAG & Indexing Settings
    INDEX_DIR: str = "indexes"
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    RERANKER_MODEL_NAME: str = "cross-encoder/ms-marco-MiniLM-L-2-v2"
    ENABLE_RERANKER: bool = True
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen2.5:3b"
    OLLAMA_TIMEOUT_SECONDS: float = 90.0
    CHUNK_SIZE: int = 850
    CHUNK_OVERLAP: int = 150
    RETRIEVAL_TOP_K: int = 6
    CANDIDATE_POOL_SIZE: int = 24
    SIMILARITY_THRESHOLD: float = 0.22

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                import json
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return v
        return ["http://localhost:5173", "http://127.0.0.1:5173"]

    @property
    def max_upload_size_bytes(self) -> int:
        """Returns the maximum allowed file size in bytes."""
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        """Ensures and returns the absolute upload directory path."""
        path = Path(self.UPLOAD_DIR)
        if not path.is_absolute():
            # Resolve relative to the backend project root
            base_dir = Path(__file__).resolve().parent.parent.parent
            path = base_dir / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def index_path(self) -> Path:
        """Ensures and returns the absolute index storage directory path."""
        path = Path(self.INDEX_DIR)
        if not path.is_absolute():
            base_dir = Path(__file__).resolve().parent.parent.parent
            path = base_dir / path
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
