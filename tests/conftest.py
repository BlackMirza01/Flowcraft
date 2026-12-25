from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

# Isolated temp DB for tests.
TEST_DB = ROOT / "data" / "test_flowcraft.db"
os.environ.setdefault("FLOWCRAFT_SECRET_KEY", "test-only-key-0123456789abcdef0123456789")
os.environ.setdefault("FLOWCRAFT_FERNET_KEY", Fernet.generate_key().decode())
os.environ["FLOWCRAFT_DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["FLOWCRAFT_SCHEDULER_POLL_SECONDS"] = "60"
os.environ["FLOWCRAFT_ALLOW_PRIVATE_HTTP"] = "false"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("FLOWCRAFT_DATABASE_URL", f"sqlite:///{db_path}")

    # Settings + engine are cached; rebuild for this DB.
    from flowcraft import config, database
    from flowcraft import main as main_mod
    from flowcraft import scheduler as sched_mod
    from flowcraft import worker as worker_mod

    config.get_settings.cache_clear()
    database.engine = database._make_engine()
    database.SessionLocal.configure(bind=database.engine)
    database.Base.metadata.drop_all(bind=database.engine)
    database.Base.metadata.create_all(bind=database.engine)

    # Don't start background threads in tests — we'll call things directly.
    class _Noop:
        def start(self):
            pass

        def stop(self):
            pass

        def enqueue(self, run_id: int):
            # Run inline so tests stay deterministic.
            db = database.SessionLocal()
            try:
                from flowcraft.engine.executor import safe_execute

                safe_execute(db, run_id)
            finally:
                db.close()

        def tick(self):
            return 0

    monkeypatch.setattr(worker_mod, "worker", _Noop())
    monkeypatch.setattr(main_mod, "worker", worker_mod.worker)
    monkeypatch.setattr(sched_mod.scheduler, "start", lambda: None)
    monkeypatch.setattr(sched_mod.scheduler, "stop", lambda: None)

    # Point worker.enqueue used by API modules.
    import flowcraft.api.runs as runs_api
    import flowcraft.api.webhooks as wh_api
    import flowcraft.scheduler as sched_api

    monkeypatch.setattr(runs_api, "worker", worker_mod.worker)
    monkeypatch.setattr(wh_api, "worker", worker_mod.worker)
    monkeypatch.setattr(sched_api, "worker", worker_mod.worker)

    from flowcraft.main import create_app
    from flowcraft.seed import seed

    seed(demo_password="password123")
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_header(client: TestClient) -> dict[str, str]:
    r = client.post(
        "/api/auth/login",
        json={"email": "builder@flowcraft.local", "password": "password123"},
    )
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}