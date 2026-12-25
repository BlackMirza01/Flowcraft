import pytest
from cryptography.fernet import Fernet
from flowcraft.config import Settings
from pydantic import ValidationError

GOOD_SECRET = "x" * 40


def _env(monkeypatch, secret=GOOD_SECRET, fernet=None):
    monkeypatch.setenv("FLOWCRAFT_SECRET_KEY", secret)
    monkeypatch.setenv("FLOWCRAFT_FERNET_KEY", fernet or Fernet.generate_key().decode())


def test_both_keys_are_required(monkeypatch):
    monkeypatch.delenv("FLOWCRAFT_SECRET_KEY", raising=False)
    monkeypatch.delenv("FLOWCRAFT_FERNET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("secret", ["too-short", "dev-only-change-me-flowcraft-secret-key-32b"])
def test_weak_or_placeholder_secret_is_rejected(monkeypatch, secret):
    _env(monkeypatch, secret=secret)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_invalid_fernet_key_is_rejected(monkeypatch):
    _env(monkeypatch, fernet="not-a-fernet-key")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_valid_settings_load(monkeypatch):
    _env(monkeypatch)
    assert Settings(_env_file=None).seed_demo_data is False


def test_demo_password_is_read_from_env_file(monkeypatch, tmp_path):
    monkeypatch.delenv("FLOWCRAFT_DEMO_PASSWORD", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(f"FLOWCRAFT_SECRET_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\nFLOWCRAFT_FERNET_KEY={Fernet.generate_key().decode()}\nFLOWCRAFT_DEMO_PASSWORD=from-env-file\n")
    assert Settings(_env_file=env_file).demo_password == "from-env-file"
