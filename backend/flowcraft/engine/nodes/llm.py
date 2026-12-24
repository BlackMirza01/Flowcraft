from __future__ import annotations

import re

from flowcraft.engine.expressions import render_value
from flowcraft.engine.nodes.base import NodeContext, NodeResult

# Tiny deterministic "classifier" — keyword buckets, no model calls.
_RULES: list[tuple[str, list[str]]] = [
    ("urgent", ["urgent", "asap", "immediately", "critical", "outage"]),
    ("billing", ["invoice", "billing", "refund", "payment", "charge"]),
    ("support", ["help", "issue", "bug", "broken", "error", "support"]),
    ("sales", ["pricing", "demo", "purchase", "buy", "quote"]),
]


def classify(text: str) -> dict:
    lowered = (text or "").lower()
    scores: dict[str, int] = {}
    for label, words in _RULES:
        scores[label] = sum(1 for w in words if re.search(rf"\b{re.escape(w)}\b", lowered))
    best = max(scores, key=scores.get) if scores else "general"
    if scores.get(best, 0) == 0:
        best = "general"
        confidence = 0.4
    else:
        total = sum(scores.values()) or 1
        confidence = round(scores[best] / total, 3)
    return {"label": best, "confidence": confidence, "scores": scores}


def run_llm(ctx: NodeContext) -> NodeResult:
    cfg = render_value(ctx.config, ctx.context)
    text = str(cfg.get("text") or cfg.get("prompt") or ctx.input_data.get("text") or "")
    # Fall back to trigger payload body/message if present.
    if not text:
        trigger = ctx.context.get("trigger") or {}
        if isinstance(trigger, dict):
            text = str(trigger.get("text") or trigger.get("message") or trigger.get("body") or "")
    result = classify(text)
    return NodeResult(output={"text": text, **result})