from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from flowcraft.models import Role, RunStatus, StepStatus


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role
    email: str


class LoginIn(BaseModel):
    # Plain str on purpose — demo accounts use *.local which EmailStr rejects.
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    role: Role

    model_config = {"from_attributes": True}


class WorkflowIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)


class WorkflowOut(BaseModel):
    id: int
    name: str
    description: str
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    version: int
    is_template: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class ScheduleIn(BaseModel):
    cron: str
    enabled: bool = True
    timezone: str = "UTC"


class ScheduleOut(BaseModel):
    id: int
    workflow_id: int
    cron: str
    enabled: bool
    next_run_at: datetime | None
    last_run_at: datetime | None
    timezone: str

    model_config = {"from_attributes": True}


class WebhookOut(BaseModel):
    id: int
    workflow_id: int
    path_token: str
    secret: str
    enabled: bool
    url_path: str

    model_config = {"from_attributes": True}


class CredentialIn(BaseModel):
    name: str
    kind: str
    payload: dict[str, Any]


class CredentialOut(BaseModel):
    id: int
    name: str
    kind: str
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class RunCreateIn(BaseModel):
    trigger_payload: dict[str, Any] = Field(default_factory=dict)


class StepRunOut(BaseModel):
    id: int
    node_id: str
    node_type: str
    status: StepStatus
    attempt: int
    input_json: str
    output_json: str
    error: str | None
    duration_ms: float | None
    started_at: datetime | None
    finished_at: datetime | None

    model_config = {"from_attributes": True}


class RunOut(BaseModel):
    id: int
    workflow_id: int
    status: RunStatus
    trigger_type: str
    trigger_payload: str
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime | None
    steps: list[StepRunOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class TemplateOut(BaseModel):
    id: int
    name: str
    description: str
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]