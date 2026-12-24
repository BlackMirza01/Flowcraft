from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from flowcraft.database import get_db
from flowcraft.deps import get_current_user, require_roles
from flowcraft.models import Role, Run, RunStatus, User, Workflow
from flowcraft.schemas import RunCreateIn, RunOut
from flowcraft.worker import worker

router = APIRouter(prefix="/api", tags=["runs"])


def _run_out(run: Run) -> RunOut:
    return RunOut.model_validate(run)


@router.post("/workflows/{workflow_id}/runs", response_model=RunOut, status_code=202)
def start_run(
    workflow_id: int,
    body: RunCreateIn | None = None,
    _user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    wf = db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    payload = (body.trigger_payload if body else {}) or {}
    run = Run(
        workflow_id=workflow_id,
        status=RunStatus.queued,
        trigger_type="manual",
        trigger_payload=json.dumps(payload),
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    worker.enqueue(run.id)
    return _run_out(run)


@router.get("/workflows/{workflow_id}/runs", response_model=list[RunOut])
def list_runs(
    workflow_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Run)
        .options(joinedload(Run.steps))
        .filter(Run.workflow_id == workflow_id)
        .order_by(Run.id.desc())
        .limit(100)
        .all()
    )
    return [_run_out(r) for r in rows]


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(
    run_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = (
        db.query(Run)
        .options(joinedload(Run.steps))
        .filter(Run.id == run_id)
        .first()
    )
    if not run:
        raise HTTPException(404, "Run not found")
    return _run_out(run)


@router.post("/runs/{run_id}/rerun", response_model=RunOut, status_code=202)
def rerun(
    run_id: int,
    _user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    old = db.get(Run, run_id)
    if not old:
        raise HTTPException(404, "Run not found")
    run = Run(
        workflow_id=old.workflow_id,
        status=RunStatus.queued,
        trigger_type="rerun",
        trigger_payload=old.trigger_payload,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    worker.enqueue(run.id)
    return _run_out(run)