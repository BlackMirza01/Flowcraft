from __future__ import annotations

from flowcraft.engine.nodes.base import NodeContext, NodeResult


def run_manual(ctx: NodeContext) -> NodeResult:
    payload = ctx.context.get("trigger") or ctx.input_data or {}
    return NodeResult(output={"trigger": "manual", "payload": payload})


def run_schedule(ctx: NodeContext) -> NodeResult:
    payload = ctx.context.get("trigger") or {}
    return NodeResult(output={"trigger": "schedule", "payload": payload})


def run_webhook(ctx: NodeContext) -> NodeResult:
    payload = ctx.context.get("trigger") or ctx.input_data or {}
    return NodeResult(output={"trigger": "webhook", "payload": payload})