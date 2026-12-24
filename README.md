# Flowcraft

I built a small DIY workflow engine — canvas editor, in-process runner, cron scheduler, and signed webhooks. Not a wrapper around someone else's automation tool; this *is* the engine.

## Run it

```bash
# API on :8103
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py

# UI on :5203 (separate terminal)
cd frontend
npm install
npm run dev
```

Login: `builder@flowcraft.local` / `password123`  
(also `admin@` and `viewer@` with the same password)

## Tests

```bash
cd backend && source .venv/bin/activate
cd .. && PYTHONPATH=backend pytest tests -q
```

Covers cycle rejection, Jinja sandbox dunders, schedule lock/no double-fire, webhook 202, If-branch skip, and private HTTP block.

## Notes

- SQLite + FastAPI + SQLAlchemy 2
- Worker is a thread pool in the API process (no Redis/Celery)
- Expressions go through Jinja2 `SandboxedEnvironment` only
- HTTP nodes refuse private/loopback IPs by default
- Emails land in `outbox/`; Slack just logs
- Credentials are Fernet-encrypted at rest

## About the code

This project was made with AI assistance. All fixing and code review was done by me ([BlackMirza01](https://github.com/BlackMirza01)).
