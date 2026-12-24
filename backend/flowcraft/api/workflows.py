from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from flowcraft.database import get_db
from flowcraft.deps import get_current_user, require_roles
from flowcraft.engine.graph import GraphValidationError, validate_graph
from flowcraft.engine.nodes import list_node_types
from flowcraft.models import Role, Schedule, User, Webhook, Workflow
from flowcraft.scheduler import compute_next
from flowcraft.schemas import (
    ScheduleIn,
    ScheduleOut,
    TemplateOut,
    WebhookOut,
    WorkflowIn,
    WorkflowOut,
)
from flowcraft.security import new_webhook_secret, new_webhook_token
from flowcraft.templates_data import ALL_TEMPLATES

router = APIRouter(prefix="/api", tags=["workflows"])


def _to_out(wf: Workflow) -> WorkflowOut:
    return WorkflowOut(
        id=wf.id,
        name=wf.name,
        description=wf.description or "",
        nodes=json.loads(wf.nodes_json or "[]"),
        edges=json.loads(wf.edges_json or "[]"),
        version=wf.version,
        is_template=wf.is_template,
        created_at=wf.created_at,
        updated_at=wf.updated_at,
    )


@router.get("/node-types")
def node_types(_user: User = Depends(get_current_user)):
    return list_node_types()


@router.get("/templates", response_model=list[TemplateOut])
def list_templates(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Workflow).filter(Workflow.is_template.is_(True)).all()
    if not rows:
        # Fall back to in-memory defs if seed hasn't run.
        return [
            TemplateOut(
                id=i + 1,
                name=t["name"],
                description=t["description"],
                nodes=t["nodes"],
                edges=t["edges"],
            )
            for i, t in enumerate(ALL_TEMPLATES)
        ]
    return [
        TemplateOut(
            id=w.id,
            name=w.name,
            description=w.description or "",
            nodes=json.loads(w.nodes_json or "[]"),
            edges=json.loads(w.edges_json or "[]"),
        )
        for w in rows
    ]


@router.get("/workflows", response_model=list[WorkflowOut])
def list_workflows(
    _user: User = Depends(require_roles(Role.admin, Role.builder, Role.viewer)),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Workflow)
        .filter(Workflow.is_template.is_(False))
        .order_by(Workflow.updated_at.desc())
        .all()
    )
    return [_to_out(w) for w in rows]


@router.post("/workflows", response_model=WorkflowOut, status_code=201)
def create_workflow(
    body: WorkflowIn,
    user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    try:
        validate_graph(body.nodes, body.edges)
    except GraphValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    wf = Workflow(
        name=body.name,
        description=body.description,
        nodes_json=json.dumps(body.nodes),
        edges_json=json.dumps(body.edges),
        created_by=user.id,
    )
    db.add(wf)
    db.commit()
    db.refresh(wf)
    return _to_out(wf)


@router.get("/workflows/{workflow_id}", response_model=WorkflowOut)
def get_workflow(
    workflow_id: int,
    _user: User = Depends(require_roles(Role.admin, Role.builder, Role.viewer)),
    db: Session = Depends(get_db),
):
    wf = db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return _to_out(wf)


@router.put("/workflows/{workflow_id}", response_model=WorkflowOut)
def update_workflow(
    workflow_id: int,
    body: WorkflowIn,
    _user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    wf = db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    try:
        validate_graph(body.nodes, body.edges)
    except GraphValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    wf.name = body.name
    wf.description = body.description
    wf.nodes_json = json.dumps(body.nodes)
    wf.edges_json = json.dumps(body.edges)
    wf.version = (wf.version or 1) + 1
    db.commit()
    db.refresh(wf)
    return _to_out(wf)


@router.delete("/workflows/{workflow_id}", status_code=204)
def delete_workflow(
    workflow_id: int,
    _user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    wf = db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    db.delete(wf)
    db.commit()
    return None


@router.post("/workflows/clone-template/{template_id}", response_model=WorkflowOut, status_code=201)
def clone_template_v2(
    template_id: int,
    user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    src = db.get(Workflow, template_id)
    if src and src.is_template:
        nodes, edges = json.loads(src.nodes_json), json.loads(src.edges_json)
        name, desc = src.name, src.description
    elif 1 <= template_id <= len(ALL_TEMPLATES):
        t = ALL_TEMPLATES[template_id - 1]
        nodes, edges, name, desc = t["nodes"], t["edges"], t["name"], t["description"]
    else:
        raise HTTPException(404, "Template not found")

    wf = Workflow(
        name=f"{name} (copy)",
        description=desc or "",
        nodes_json=json.dumps(nodes),
        edges_json=json.dumps(edges),
        created_by=user.id,
        is_template=False,
    )
    db.add(wf)
    db.commit()
    db.refresh(wf)
    return _to_out(wf)


@router.post("/workflows/{workflow_id}/schedules", response_model=ScheduleOut, status_code=201)
def add_schedule(
    workflow_id: int,
    body: ScheduleIn,
    _user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    wf = db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    try:
        nxt = compute_next(body.cron)
    except Exception as exc:
        raise HTTPException(400, f"Bad cron: {exc}") from exc
    sched = Schedule(
        workflow_id=workflow_id,
        cron=body.cron,
        enabled=body.enabled,
        timezone=body.timezone,
        next_run_at=nxt if body.enabled else None,
    )
    db.add(sched)
    db.commit()
    db.refresh(sched)
    return sched


@router.get("/workflows/{workflow_id}/schedules", response_model=list[ScheduleOut])
def list_schedules(
    workflow_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(Schedule).filter(Schedule.workflow_id == workflow_id).all()


@router.post("/workflows/{workflow_id}/webhooks", response_model=WebhookOut, status_code=201)
def create_webhook(
    workflow_id: int,
    _user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    wf = db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    token = new_webhook_token()
    secret = new_webhook_secret()
    wh = Webhook(workflow_id=workflow_id, path_token=token, secret=secret, enabled=True)
    db.add(wh)
    db.commit()
    db.refresh(wh)
    return WebhookOut(
        id=wh.id,
        workflow_id=wh.workflow_id,
        path_token=wh.path_token,
        secret=wh.secret,
        enabled=wh.enabled,
        url_path=f"/api/hooks/{wh.path_token}",
    )


@router.get("/workflows/{workflow_id}/webhooks", response_model=list[WebhookOut])
def list_webhooks(
    workflow_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(Webhook).filter(Webhook.workflow_id == workflow_id).all()
    return [
        WebhookOut(
            id=w.id,
            workflow_id=w.workflow_id,
            path_token=w.path_token,
            secret=w.secret,
            enabled=w.enabled,
            url_path=f"/api/hooks/{w.path_token}",
        )
        for w in rows
    ]