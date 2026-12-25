from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient


def test_cycle_rejected(client: TestClient, auth_header: dict):
    body = {
        "name": "loopy",
        "nodes": [
            {"id": "a", "type": "manual", "data": {"type": "manual"}},
            {"id": "b", "type": "delay", "data": {"type": "delay", "config": {"seconds": 0}}},
        ],
        "edges": [
            {"id": "e1", "source": "a", "target": "b"},
            {"id": "e2", "source": "b", "target": "a"},
        ],
    }
    r = client.post("/api/workflows", json=body, headers=auth_header)
    assert r.status_code == 400
    assert "cycle" in r.json()["detail"].lower()


def test_expression_sandbox_blocks_dunders():
    from flowcraft.engine.expressions import (
        ExpressionError,
        assert_safe_expression,
        render_expression,
    )

    with pytest.raises(ExpressionError):
        assert_safe_expression("{{ foo.__class__ }}")
    with pytest.raises(ExpressionError):
        render_expression("{{ trigger.__globals__ }}", {"trigger": {}})


def test_schedule_does_not_double_fire(client: TestClient, auth_header: dict):
    from flowcraft.database import SessionLocal
    from flowcraft.models import Run, Schedule
    from flowcraft.scheduler import Scheduler

    # Make a tiny workflow + due schedule.
    wf = client.post(
        "/api/workflows",
        headers=auth_header,
        json={
            "name": "sched-demo",
            "nodes": [{"id": "m", "type": "manual", "data": {"type": "manual"}}],
            "edges": [],
        },
    )
    assert wf.status_code == 201
    wf_id = wf.json()["id"]

    db = SessionLocal()
    try:
        past = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=2)
        sched = Schedule(
            workflow_id=wf_id,
            cron="*/5 * * * *",
            enabled=True,
            next_run_at=past,
        )
        db.add(sched)
        db.commit()
        db.refresh(sched)
        sched_id = sched.id
    finally:
        db.close()

    s = Scheduler()
    n1 = s.tick()
    n2 = s.tick()
    assert n1 == 1
    assert n2 == 0

    db = SessionLocal()
    try:
        runs = db.query(Run).filter(Run.workflow_id == wf_id, Run.trigger_type == "schedule").all()
        assert len(runs) == 1
        sched = db.get(Schedule, sched_id)
        assert sched.next_run_at is not None
        assert sched.next_run_at > past
        assert sched.locked_at is None
    finally:
        db.close()


def test_webhook_returns_202(client: TestClient, auth_header: dict):
    wf = client.post(
        "/api/workflows",
        headers=auth_header,
        json={
            "name": "hook-demo",
            "nodes": [
                {"id": "w", "type": "webhook", "data": {"type": "webhook"}},
                {
                    "id": "s",
                    "type": "slack",
                    "data": {"type": "slack", "config": {"channel": "#t", "text": "hi {{ trigger.x }}"}},
                },
            ],
            "edges": [{"id": "e", "source": "w", "target": "s"}],
        },
    )
    assert wf.status_code == 201
    wf_id = wf.json()["id"]
    wh = client.post(f"/api/workflows/{wf_id}/webhooks", headers=auth_header)
    assert wh.status_code == 201
    token = wh.json()["path_token"]
    secret = wh.json()["secret"]

    r = client.post(
        f"/api/hooks/{token}",
        headers={"X-Flowcraft-Secret": secret},
        json={"x": 1, "order_id": "A-1"},
    )
    assert r.status_code == 202
    assert "run_id" in r.json()

    bad = client.post(f"/api/hooks/{token}", json={"x": 1})
    assert bad.status_code == 401


def test_if_branch_skip(client: TestClient, auth_header: dict):
    wf = client.post(
        "/api/workflows",
        headers=auth_header,
        json={
            "name": "branch-demo",
            "nodes": [
                {"id": "m", "type": "manual", "data": {"type": "manual"}},
                {
                    "id": "iff",
                    "type": "if",
                    "data": {"type": "if", "config": {"condition": "trigger.flag == true"}},
                },
                {
                    "id": "yes",
                    "type": "slack",
                    "data": {"type": "slack", "config": {"channel": "#y", "text": "yes"}},
                },
                {
                    "id": "no",
                    "type": "slack",
                    "data": {"type": "slack", "config": {"channel": "#n", "text": "no"}},
                },
            ],
            "edges": [
                {"id": "e1", "source": "m", "target": "iff"},
                {"id": "e2", "source": "iff", "target": "yes", "sourceHandle": "true"},
                {"id": "e3", "source": "iff", "target": "no", "sourceHandle": "false"},
            ],
        },
    )
    wf_id = wf.json()["id"]
    run = client.post(
        f"/api/workflows/{wf_id}/runs",
        headers=auth_header,
        json={"trigger_payload": {"flag": False}},
    )
    assert run.status_code == 202
    run_id = run.json()["id"]

    detail = client.get(f"/api/runs/{run_id}", headers=auth_header)
    assert detail.status_code == 200
    steps = {s["node_id"]: s["status"] for s in detail.json()["steps"]}
    assert steps["yes"] == "skipped"
    assert steps["no"] == "success"
    assert detail.json()["status"] == "success"


def test_http_private_ip_blocked(client: TestClient, auth_header: dict):
    from flowcraft.engine.nodes.http_node import PrivateIPBlocked, assert_url_allowed

    with pytest.raises(PrivateIPBlocked):
        assert_url_allowed("http://127.0.0.1/secret")
    with pytest.raises(PrivateIPBlocked):
        assert_url_allowed("http://192.168.1.10/x")
    with pytest.raises(PrivateIPBlocked):
        assert_url_allowed("http://10.0.0.5/x")

    wf = client.post(
        "/api/workflows",
        headers=auth_header,
        json={
            "name": "ssrf-demo",
            "nodes": [
                {"id": "m", "type": "manual", "data": {"type": "manual"}},
                {
                    "id": "h",
                    "type": "http",
                    "data": {
                        "type": "http",
                        "config": {"url": "http://127.0.0.1:1/", "method": "GET"},
                    },
                },
            ],
            "edges": [{"id": "e", "source": "m", "target": "h"}],
        },
    )
    wf_id = wf.json()["id"]
    run = client.post(
        f"/api/workflows/{wf_id}/runs",
        headers=auth_header,
        json={"trigger_payload": {}},
    )
    run_id = run.json()["id"]
    detail = client.get(f"/api/runs/{run_id}", headers=auth_header).json()
    assert detail["status"] == "failed"
    assert "private" in (detail["error"] or "").lower() or "blocked" in (detail["error"] or "").lower()


def test_login_builder(client: TestClient):
    r = client.post(
        "/api/auth/login",
        json={"email": "builder@flowcraft.local", "password": "password123"},
    )
    assert r.status_code == 200
    assert r.json()["role"] == "builder"