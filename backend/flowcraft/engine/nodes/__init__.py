from __future__ import annotations

from typing import Any, Callable

from flowcraft.engine.nodes.base import NodeContext, NodeResult
from flowcraft.engine.nodes import (
    delay,
    email_node,
    http_node,
    if_node,
    llm,
    slack_node,
    transform,
    triggers,
)

NodeHandler = Callable[[NodeContext], NodeResult]

REGISTRY: dict[str, NodeHandler] = {
    "manual": triggers.run_manual,
    "schedule": triggers.run_schedule,
    "webhook": triggers.run_webhook,
    "http": http_node.run_http,
    "transform": transform.run_transform,
    "if": if_node.run_if,
    "delay": delay.run_delay,
    "email": email_node.run_email,
    "slack": slack_node.run_slack,
    "llm": llm.run_llm,
}


def get_handler(node_type: str) -> NodeHandler:
    key = (node_type or "").lower().strip()
    if key not in REGISTRY:
        raise KeyError(f"Unknown node type: {node_type}")
    return REGISTRY[key]


def list_node_types() -> list[dict[str, Any]]:
    return [
        {"type": "manual", "label": "Manual Trigger", "category": "trigger"},
        {"type": "schedule", "label": "Schedule", "category": "trigger"},
        {"type": "webhook", "label": "Webhook", "category": "trigger"},
        {"type": "http", "label": "HTTP Request", "category": "action"},
        {"type": "transform", "label": "Transform", "category": "action"},
        {"type": "if", "label": "If / Branch", "category": "logic"},
        {"type": "delay", "label": "Delay", "category": "logic"},
        {"type": "email", "label": "Email (outbox)", "category": "action"},
        {"type": "slack", "label": "Slack (log)", "category": "action"},
        {"type": "llm", "label": "LLM Classifier", "category": "action"},
    ]