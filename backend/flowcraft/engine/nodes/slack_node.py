from __future__ import annotations

import logging

from flowcraft.engine.expressions import render_value
from flowcraft.engine.nodes.base import NodeContext, NodeResult

log = logging.getLogger("flowcraft.slack")


def run_slack(ctx: NodeContext) -> NodeResult:
    # MVP: just log it. Wiring a real webhook is a credential away.
    cfg = render_value(ctx.config, ctx.context)
    channel = cfg.get("channel") or "#general"
    text = cfg.get("text") or cfg.get("message") or ""
    log.info("slack -> %s: %s", channel, text)
    print(f"[slack] {channel}: {text}")
    return NodeResult(output={"channel": channel, "text": text, "delivered": "logged"})