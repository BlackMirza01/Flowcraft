from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDERS = ("change-me", "changeme", "dev-secret", "replace-me")

# Keep data next to the project so restarts don't surprise you.
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
OUTBOX_DIR = ROOT / "outbox"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FLOWCRAFT_", env_file=".env", extra="ignore")

    secret_key: str = Field(min_length=32)
    # Encrypts stored credentials. Generate with: Fernet.generate_key()
    fernet_key: str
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
    host: str = "127.0.0.1"
    port: int = 8103
    seed_demo_data: bool = False
    # Shared password for the demo users; a random one is generated when empty
    demo_password: str = ""
    login_max_failures: int = 5
    login_window_seconds: int = 900
    max_webhook_body_bytes: int = 1_000_000

    @field_validator("secret_key")
    @classmethod
    def _no_placeholder(cls, value: str) -> str:
        if any(p in value.lower() for p in _PLACEHOLDERS):
            raise ValueError("secret_key must not be a placeholder value")
        return value

    @field_validator("fernet_key")
    @classmethod
    def _valid_fernet_key(cls, value: str) -> str:
        try:
            Fernet(value.encode())
        except ValueError as exc:
            raise ValueError("fernet_key must be a valid Fernet key") from exc
        return value


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()  # type: ignore[call-arg]