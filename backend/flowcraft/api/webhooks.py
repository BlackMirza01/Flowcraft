from __future__ import annotations

import hmac
import json
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request
from sqlalchemy.orm import Session

from flowcraft.config import get_settings
from flowcraft.database import SessionLocal
from flowcraft.models import Run, RunStatus, Webhook
from flowcraft.worker import worker

router = APIRouter(tags=["webhooks"])

# Headers that must never be copied into the stored trigger payload.
_SENSITIVE_HEADERS = {"authorization", "proxy-authorization", "cookie", "x-flowcraft-secret"}


async def _read_body(request: Request, limit: int) -> bytes:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise HTTPException(413, "Payload too large")
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise HTTPException(413, "Payload too large")
        chunks.append(chunk)
    return b"".join(chunks)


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
        if not x_flowcraft_secret or not hmac.compare_digest(
            x_flowcraft_secret.encode(), wh.secret.encode()
        ):
            raise HTTPException(401, "Bad webhook secret")

        raw = await _read_body(request, get_settings().max_webhook_body_bytes)
        body: Any
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            body = {"raw": raw.decode("utf-8", errors="replace")}

        payload = {
            "method": request.method,
            "headers": {k: v for k, v in request.headers.items() if k.lower() not in _SENSITIVE_HEADERS},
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