from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Keep data next to the project so restarts don't surprise you.
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
OUTBOX_DIR = ROOT / "outbox"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FLOWCRAFT_", env_file=".env", extra="ignore")

    secret_key: str = "dev-only-change-me-flowcraft-secret-key-32b"
    # Fernet needs 32 url-safe base64-encoded bytes — this is a fixed dev key.
    fernet_key: str = "EW_AGKN7q1LTvNoRxWiS3ZNTXg_soC9PmxpBJQxV0E4="
    database_url: str = f"sqlite:///{DATA_DIR / 'flowcraft.db'}"
    token_expire_minutes: int = 1440
    worker_threads: int = 4
    max_steps_per_run: int = 200
    max_run_seconds: int = 300
    default_node_retries: int = 2
    scheduler_poll_seconds: int = 15
    schedule_lock_seconds: int = 55
    allow_private_http: bool = False
    cors_origins: str = "http://127.0.0.1:5203,http://localhost:5203"


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()