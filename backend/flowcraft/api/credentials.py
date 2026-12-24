from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from flowcraft.database import get_db
from flowcraft.deps import require_roles
from flowcraft.models import Credential, Role, User
from flowcraft.schemas import CredentialIn, CredentialOut
from flowcraft.security import encrypt_secret

router = APIRouter(prefix="/api/credentials", tags=["credentials"])


@router.get("", response_model=list[CredentialOut])
def list_credentials(
    _user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    return db.query(Credential).order_by(Credential.name).all()


@router.post("", response_model=CredentialOut, status_code=201)
def create_credential(
    body: CredentialIn,
    user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    if db.query(Credential).filter(Credential.name == body.name).first():
        raise HTTPException(400, "Credential name already exists")
    row = Credential(
        name=body.name,
        kind=body.kind,
        encrypted_payload=encrypt_secret(json.dumps(body.payload)),
        created_by=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{cred_id}", status_code=204)
def delete_credential(
    cred_id: int,
    _user: User = Depends(require_roles(Role.admin, Role.builder)),
    db: Session = Depends(get_db),
):
    row = db.get(Credential, cred_id)
    if not row:
        raise HTTPException(404, "Not found")
    db.delete(row)
    db.commit()
    return None