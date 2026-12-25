from __future__ import annotations

import json
import logging
import secrets

from flowcraft.config import get_settings
from flowcraft.database import SessionLocal, init_db
from flowcraft.models import Role, Schedule, User, Webhook, Workflow
from flowcraft.scheduler import compute_next
from flowcraft.security import hash_password, new_webhook_secret, new_webhook_token
from flowcraft.templates_data import ALL_TEMPLATES, API_COMPARE, ORDERS_TO_SLACK

log = logging.getLogger("flowcraft.seed")


def seed(demo_password: str | None = None) -> None:
    init_db()
    db = SessionLocal()
    try:
        demo_password = demo_password or get_settings().demo_password or secrets.token_urlsafe(12)
        pw_hash = hash_password(demo_password)
        users = [
            ("admin@flowcraft.local", Role.admin),
            ("builder@flowcraft.local", Role.builder),
            ("viewer@flowcraft.local", Role.viewer),
        ]
        created = False
        for email, role in users:
            if not db.query(User).filter(User.email == email).first():
                db.add(User(email=email, password_hash=pw_hash, role=role))
                created = True
        db.commit()

        builder = db.query(User).filter(User.email == "builder@flowcraft.local").first()

        # Template copies (is_template=True) for the gallery.
        for t in ALL_TEMPLATES:
            exists = (
                db.query(Workflow)
                .filter(Workflow.name == t["name"], Workflow.is_template.is_(True))
                .first()
            )
            if not exists:
                db.add(
                    Workflow(
                        name=t["name"],
                        description=t["description"],
                        nodes_json=json.dumps(t["nodes"]),
                        edges_json=json.dumps(t["edges"]),
                        is_template=True,
                        created_by=builder.id if builder else None,
                    )
                )
        db.commit()

        # Live demo workflows you can actually run.
        demos = [
            ("Demo: Orders → Slack", ORDERS_TO_SLACK, True),
            ("Demo: Form → LLM branch", ALL_TEMPLATES[1], False),
            ("Demo: API compare", API_COMPARE, False),
        ]
        for name, tmpl, with_webhook in demos:
            wf = db.query(Workflow).filter(Workflow.name == name).first()
            if not wf:
                wf = Workflow(
                    name=name,
                    description=tmpl["description"],
                    nodes_json=json.dumps(tmpl["nodes"]),
                    edges_json=json.dumps(tmpl["edges"]),
                    is_template=False,
                    created_by=builder.id if builder else None,
                )
                db.add(wf)
                db.commit()
                db.refresh(wf)

            if with_webhook and not db.query(Webhook).filter(Webhook.workflow_id == wf.id).first():
                db.add(
                    Webhook(
                        workflow_id=wf.id,
                        path_token=new_webhook_token(),
                        secret=new_webhook_secret(),
                        enabled=True,
                    )
                )
                db.commit()

            if name.startswith("Demo: API") and not db.query(Schedule).filter(Schedule.workflow_id == wf.id).first():
                db.add(
                    Schedule(
                        workflow_id=wf.id,
                        cron="0 * * * *",
                        enabled=True,
                        next_run_at=compute_next("0 * * * *"),
                    )
                )
                db.commit()

        log.info("seed ok")
        if created:
            print(f"Seeded. Demo users: admin@, builder@, viewer@flowcraft.local / {demo_password}")
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    seed()