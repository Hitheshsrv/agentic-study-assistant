"""
Centralized application configuration.

We use pydantic-settings instead of raw os.environ calls because it gives us:
  1. Type validation at startup (fail fast if a key is missing/wrong type)
  2. A single typed object (`settings`) to import everywhere instead of
     scattering os.getenv() calls throughout the codebase
  3. Automatic .env file loading
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # --- Required secrets ---
    XAI_API_KEY: str
    TAVILY_API_KEY: str

    # --- CORS / networking ---
    FRONTEND_ORIGIN_URL: str = "http://localhost:3000"

    # --- Model / behavior tuning (safe defaults, overridable via .env) ---
    XAI_MODEL: str = "openai/gpt-oss-20b"
    XAI_BASE_URL: str = "https://api.groq.com/openai/v1/chat/completions"
    MAX_TOOL_CALLS: int = 5
    REQUEST_TIMEOUT_SECONDS: float = 60.0

    # --- Phase 2: RAG / vector DB ---
    QDRANT_STORAGE_PATH: str = "./qdrant_storage"
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 25
    CHUNK_SIZE_CHARS: int = 800
    CHUNK_OVERLAP_CHARS: int = 100

    # --- Phase 2: code execution sandbox ---
    CODE_EXEC_TIMEOUT_SECONDS: int = 5
    CODE_EXEC_MEMORY_LIMIT_MB: int = 512

    # --- Phase 2: memory / context window ---
    MAX_CONTEXT_TOKENS: int = 8000
    # Rough chars-per-token heuristic used for local trimming without
    # pulling in a full tokenizer dependency (tiktoken isn't guaranteed
    # to have a Grok-compatible encoding, so we deliberately stay
    # approximate and conservative here — see core/memory.py).
    APPROX_CHARS_PER_TOKEN: int = 4

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


# Instantiate once at import time. If required env vars are missing,
# this raises a pydantic ValidationError immediately on app startup,
# rather than failing mysteriously mid-request.
settings = Settings()
