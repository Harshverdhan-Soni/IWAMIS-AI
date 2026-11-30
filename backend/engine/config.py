# backend/engine/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Domain pack
    DOMAIN_DIR: str = "../domains/wamis"

    # Data source. IWAMIS-AI never connects to the live IWAMS application.
    #   demo — realistic SAMPLE rows generated in code (UI design / demos; no database)
    #   dump — the restored J&K PWD dump (offline snapshot) in iwamis-db, read-only
    DATA_MODE: str = "demo"
    # Show a data-source note in the UI (banner + scope line). Off by default:
    # the client-facing UI does not mention "demo". Turn on for internal reviews.
    SHOW_DATA_NOTICE: bool = False
    # Figure integrity: true = refuse to run on generated sample data (set in production)
    REQUIRE_SOURCE_DATA: bool = False

    # Read-only WAMIS data DB (restored dump). Connect as the SELECT-only role.
    DATA_DB_URL: str = "postgresql+asyncpg://iwamis_ro:change-me@localhost:5440/iwamis_jkpwd"
    DATA_STATEMENT_TIMEOUT_MS: int = 15000

    # IWAMIS-AI state DB (users, audit). Default: a local SQLite file, so demo mode
    # needs no Postgres. With the dump restored you may point this at iwamis_state.
    STATE_DB_URL: str = "sqlite+aiosqlite:///./data/iwamis_state.db"

    # Auth
    JWT_SECRET: str = "dev-only-change-me"
    JWT_TTL_MINUTES: int = 480
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 15

    # LLM (host Ollama, shared — never reconfigured by IWAMIS)
    LLM_ENABLED: bool = True
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    LLM_FAST_MODEL: str = "llama3.1:8b"     # routing fallback + narration (already in shared Ollama)
    LLM_HEAVY_MODEL: str = "llama3.1:8b"    # escalation only
    LLM_TIMEOUT_S: float = 60.0
    LLM_NUM_CTX: int = 4096

    # CORS (frontend is served by nginx on the same origin; this is for dev)
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3010"


settings = Settings()
