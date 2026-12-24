from __future__ import annotations

import json
import logging
import time
import traceback
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from flowcraft.config import get_settings
from flowcraft.engine.graph import build_adjacency, topological_order
from flowcraft.engine.nodes import get_handler
from flowcraft.engine.nodes.base import NodeContext
from flowcraft.models import Run, RunStatus, StepRun, StepStatus, Workflow

log = logging.getLogger("flowcraft.executor")


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _node_type(node: dict[str, Any]) -> str:
    return str(node.get("type") or (node.get("data") or {}).get("type") or "manual")


def _node_config(node: dict[str, Any]) -> dict[str, Any]:
    data = node.get("data") or {}
    cfg = data.get("config")
    if isinstance(cfg, dict):
        return cfg
    # Allow flat data fields as config (minus type/label).
    return {k: v for k, v in data.items() if k not in {"type", "label", "name"}}


def _predecessors(
    node_id: str, edges: list[dict[str, Any]]
) -> list[tuple[str, str | None]]:
    preds = []
    for e in edges:
        src = str(e.get("source") or e.get("from") or "")
        dst = str(e.get("target") or e.get("to") or "")
        if dst == node_id:
            handle = e.get("sourceHandle") or e.get("handle")
            preds.append((src, str(handle) if handle is not None else None))
    return preds


def execute_run(db: Session, run_id: int) -> Run:
    settings = get_settings()
    run = db.get(Run, run_id)
    if run is None:
        raise ValueError(f"Run {run_id} not found")

    workflow = db.get(Workflow, run.workflow_id)
    if workflow is None:
        run.status = RunStatus.failed
        run.error = "Workflow missing"
        run.finished_at = _now()
        db.commit()
        return run

    nodes = _loads(workflow.nodes_json, [])
    edges = _loads(workflow.edges_json, [])
    node_map = {str(n["id"]): n for n in nodes}
    try:
        order = topological_order(nodes, edges)
        _, adj = build_adjacency(nodes, edges)
    except Exception as exc:
        run.status = RunStatus.failed
        run.error = str(exc)
        run.finished_at = _now()
        db.commit()
        return run

    trigger_payload = _loads(run.trigger_payload, {})
    run.status = RunStatus.running
    run.started_at = _now()
    db.commit()

    context: dict[str, Any] = {
        "trigger": trigger_payload,
        "nodes": {},
    }
    skipped: set[str] = set()
    steps_done = 0
    deadline = time.monotonic() + settings.max_run_seconds

    for node_id in order:
        if time.monotonic() > deadline:
            run.status = RunStatus.failed
            run.error = "Run exceeded time limit"
            run.finished_at = _now()
            db.commit()
            return run
        if steps_done >= settings.max_steps_per_run:
            run.status = RunStatus.failed
            run.error = "Run exceeded step limit"
            run.finished_at = _now()
            db.commit()
            return run

        node = node_map[node_id]
        ntype = _node_type(node)

        if node_id in skipped:
            step = StepRun(
                run_id=run.id,
                node_id=node_id,
                node_type=ntype,
                status=StepStatus.skipped,
                input_json="{}",
                output_json="{}",
                started_at=_now(),
                finished_at=_now(),
                duration_ms=0,
            )
            db.add(step)
            db.commit()
            continue

        # Build input from predecessor outputs (skip if all preds skipped — shouldn't happen).
        preds = _predecessors(node_id, edges)
        input_data: dict[str, Any] = {}
        if preds:
            for src, _handle in preds:
                if src in skipped:
                    continue
                if src in context["nodes"]:
                    input_data[src] = context["nodes"][src]
            if len(preds) == 1:
                only = preds[0][0]
                if only in context["nodes"]:
                    input_data = {**context["nodes"][only], **input_data}
        else:
            input_data = dict(trigger_payload) if isinstance(trigger_payload, dict) else {"value": trigger_payload}

        retries = int((node.get("data") or {}).get("retries", settings.default_node_retries))
        backoff = float((node.get("data") or {}).get("backoff_seconds", 0.5))
        cfg = _node_config(node)

        last_error: str | None = None
        success = False
        for attempt in range(1, max(1, retries) + 2):  # retries=2 => 3 attempts
            steps_done += 1
            step = StepRun(
                run_id=run.id,
                node_id=node_id,
                node_type=ntype,
                status=StepStatus.running,
                attempt=attempt,
                input_json=json.dumps(input_data, default=str),
                started_at=_now(),
            )
            db.add(step)
            db.commit()
            db.refresh(step)

            t0 = time.perf_counter()
            try:
                handler = get_handler(ntype)
                result = handler(
                    NodeContext(
                        node_id=node_id,
                        node_type=ntype,
                        config=cfg,
                        context=context,
                        input_data=input_data,
                    )
                )
                duration = (time.perf_counter() - t0) * 1000
                step.status = StepStatus.success
                step.output_json = json.dumps(result.output, default=str)
                step.duration_ms = duration
                step.finished_at = _now()
                db.commit()

                context["nodes"][node_id] = result.output
                # Also expose under node id for Jinja: {{ nodes.http1.body }}
                context[node_id] = result.output

                # If-branch pruning: skip nodes only reachable via the other handle.
                if ntype == "if" and result.branch:
                    chosen = result.branch.lower()
                    for dst, handle in adj.get(node_id, []):
                        h = (handle or "").lower() if handle else ""
                        # Edges without a handle count as true-ish default.
                        takes = (h == chosen) or (not h and chosen == "true")
                        if not takes:
                            _mark_skip_subtree(dst, adj, skipped, node_map)
                success = True
                break
            except Exception as exc:
                duration = (time.perf_counter() - t0) * 1000
                last_error = f"{type(exc).__name__}: {exc}"
                step.status = StepStatus.failed
                step.error = last_error
                step.duration_ms = duration
                step.finished_at = _now()
                step.output_json = json.dumps({"error": last_error})
                db.commit()
                log.warning("step %s failed attempt %s: %s", node_id, attempt, last_error)
                if attempt <= retries:
                    time.sleep(backoff * (2 ** (attempt - 1)))
                    continue
                break

        if not success:
            run.status = RunStatus.failed
            run.error = last_error or "Node failed"
            run.finished_at = _now()
            db.commit()
            return run

    run.status = RunStatus.success
    run.finished_at = _now()
    db.commit()
    db.refresh(run)
    return run


def _mark_skip_subtree(
    start: str,
    adj: dict[str, list[tuple[str, str | None]]],
    skipped: set[str],
    node_map: dict[str, Any],
) -> None:
    stack = [start]
    while stack:
        cur = stack.pop()
        if cur in skipped or cur not in node_map:
            continue
        skipped.add(cur)
        for nxt, _ in adj.get(cur, []):
            stack.append(nxt)


def safe_execute(db: Session, run_id: int) -> None:
    try:
        execute_run(db, run_id)
    except Exception:
        log.exception("execute_run crashed for %s", run_id)
        run = db.get(Run, run_id)
        if run:
            run.status = RunStatus.failed
            run.error = traceback.format_exc()[-2000:]
            run.finished_at = _now()
            db.commit()