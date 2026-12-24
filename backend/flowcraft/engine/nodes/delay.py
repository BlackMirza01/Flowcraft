from __future__ import annotations

import time

from flowcraft.engine.expressions import render_value
from flowcraft.engine.nodes.base import NodeContext, NodeResult


def run_delay(ctx: NodeContext) -> NodeResult:
    cfg = render_value(ctx.config, ctx.context)
    seconds = float(cfg.get("seconds") or cfg.get("delay") or 0)
    # Cap so a misconfigured node can't eat the worker forever.
    seconds = max(0.0, min(seconds, 30.0))
    if seconds:
        time.sleep(seconds)
    return NodeResult(output={"delayed_seconds": seconds})