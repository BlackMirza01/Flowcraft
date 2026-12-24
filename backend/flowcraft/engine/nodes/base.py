from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class NodeResult:
    output: dict[str, Any] = field(default_factory=dict)
    # For If nodes: which branch handle won ("true" / "false").
    branch: str | None = None


@dataclass
class NodeContext:
    node_id: str
    node_type: str
    config: dict[str, Any]
    # Accumulated outputs keyed by node id, plus trigger payload under "trigger".
    context: dict[str, Any]
    # Convenience: last upstream payload merged in.
    input_data: dict[str, Any] = field(default_factory=dict)