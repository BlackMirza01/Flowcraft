from __future__ import annotations

import jmespath

from flowcraft.engine.expressions import render_value
from flowcraft.engine.nodes.base import NodeContext, NodeResult


def run_transform(ctx: NodeContext) -> NodeResult:
    cfg = render_value(ctx.config, ctx.context)
    expression = cfg.get("expression") or cfg.get("jmespath") or "@"
    # Search against the full run context so you can do nodes.http1.body.items
    data = {"input": ctx.input_data, **ctx.context}
    result = jmespath.search(expression, data)
    return NodeResult(output={"result": result, "expression": expression})