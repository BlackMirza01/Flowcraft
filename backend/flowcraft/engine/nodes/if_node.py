from __future__ import annotations

from flowcraft.engine.expressions import eval_condition, render_value
from flowcraft.engine.nodes.base import NodeContext, NodeResult


def run_if(ctx: NodeContext) -> NodeResult:
    cfg = render_value(ctx.config, ctx.context)
    expr = str(cfg.get("condition") or cfg.get("expression") or "false")
    # Merge input into context for nicer conditions like input.score > 5
    merged = {**ctx.context, "input": ctx.input_data}
    ok = eval_condition(expr, merged)
    branch = "true" if ok else "false"
    return NodeResult(output={"condition": expr, "result": ok, "branch": branch}, branch=branch)