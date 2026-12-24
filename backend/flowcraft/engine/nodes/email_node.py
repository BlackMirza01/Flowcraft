from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from flowcraft.config import OUTBOX_DIR
from flowcraft.engine.expressions import render_value
from flowcraft.engine.nodes.base import NodeContext, NodeResult


def run_email(ctx: NodeContext) -> NodeResult:
    cfg = render_value(ctx.config, ctx.context)
    to = cfg.get("to") or "nobody@example.com"
    subject = cfg.get("subject") or "(no subject)"
    body = cfg.get("body") or ""

    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    path = Path(OUTBOX_DIR) / f"email_{stamp}_{ctx.node_id}.json"
    payload = {
        "to": to,
        "subject": subject,
        "body": body,
        "node_id": ctx.node_id,
        "written_at": stamp,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return NodeResult(output={"outbox_path": str(path), "to": to, "subject": subject})