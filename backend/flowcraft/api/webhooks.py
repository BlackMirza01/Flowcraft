from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request
from sqlalchemy.orm import Session

from flowcraft.database import SessionLocal
from flowcraft.models import Run, RunStatus, Webhook
from flowcraft.worker import worker

router = APIRouter(tags=["webhooks"])


@router.api_route("/api/hooks/{path_token}", methods=["GET", "POST"], status_code=202)
async def inbound_webhook(
    path_token: str,
    request: Request,
    x_flowcraft_secret: str | None = Header(default=None, alias="X-Flowcraft-Secret"),
):
    db: Session = SessionLocal()
    try:
        wh = (
            db.query(Webhook)
            .filter(Webhook.path_token == path_token, Webhook.enabled.is_(True))
            .first()
        )
        if not wh:
            raise HTTPException(404, "Unknown webhook")
        if not x_flowcraft_secret or x_flowcraft_secret != wh.secret:
            raise HTTPException(401, "Bad webhook secret")

        body: Any
        try:
            body = await request.json()
        except Exception:
            raw = await request.body()
            body = {"raw": raw.decode("utf-8", errors="replace")}

        payload = {
            "method": request.method,
            "headers": {k: v for k, v in request.headers.items() if k.lower() != "x-flowcraft-secret"},
            "query": dict(request.query_params),
            "body": body,
            # Flatten common fields onto trigger for easier expressions.
            **(body if isinstance(body, dict) else {}),
        }
        run = Run(
            workflow_id=wh.workflow_id,
            status=RunStatus.queued,
            trigger_type="webhook",
            trigger_payload=json.dumps(payload, default=str),
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        worker.enqueue(run.id)
        return {"status": "accepted", "run_id": run.id}
    finally:
        db.close()