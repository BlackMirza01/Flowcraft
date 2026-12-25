# Flowcraft

I built a small DIY workflow engine — canvas editor, in-process runner, cron scheduler, and signed webhooks. Not a wrapper around someone else's automation tool; this *is* the engine.

## What was fixed and improved

After the first version, the project went through a round of review, fixes and testing. The commit history shows each step.

**Security**

- The app refuses to start without a strong secret key. Keys and demo passwords come from `.env` instead of the source code.
- Login attempts are limited to 5 failures per 15 minutes for each address and email.
- HTTP nodes connect to the exact address that was validated, which closes a DNS rebinding hole in the private network block.
- Workflow expressions have size limits, so a hostile template cannot exhaust memory or CPU.
- Webhook secrets are compared in constant time, request bodies are capped, and sensitive headers are not stored.
- Password hashing was raised to 600,000 PBKDF2 iterations.
- The server listens on `127.0.0.1` by default instead of every network interface.

**Setup and packages**

- Demo data is created only when asked for, not on every startup.

**Testing**

- 29 automated backend tests pass, including new ones for these fixes.
- The app was started from a clean copy, then checked for page loading, login, rejected wrong passwords and API responses.
- GitHub Actions runs linting, tests, dependency audits and a secret scan on every push.

## Run it

```bash
# API on :8103
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then set FLOWCRAFT_SECRET_KEY and FLOWCRAFT_FERNET_KEY
python -m flowcraft.seed   # optional: demo users and templates
python run.py

# UI on :5203 (separate terminal)
cd frontend
npm install
npm run dev
```

Demo users: `admin@`, `builder@`, `viewer@flowcraft.local`. `python -m flowcraft.seed` prints their shared password (or set `FLOWCRAFT_DEMO_PASSWORD`). Setting `FLOWCRAFT_SEED_DEMO_DATA=true` seeds on every startup instead.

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
- HTTP nodes refuse private/loopback IPs by default: the host is resolved once and the request connects to that validated address, so a second DNS answer cannot redirect it
- Expressions are size-capped (repeated sequences, large powers, output length)
- Webhook secrets are compared in constant time and request bodies are capped (`FLOWCRAFT_MAX_WEBHOOK_BODY_BYTES`)
- Failed logins are throttled per client address and email
- Emails land in `outbox/`; Slack just logs
- Credentials are Fernet-encrypted at rest

## Development

```bash
make install   # Python dev tools and frontend dependencies
make check     # ruff, tests, bandit, pip-audit, frontend lint and build
```

CI runs the same checks on every push and pull request, plus a secret scan with gitleaks. To run the linters before each commit: `pip install pre-commit && pre-commit install`.

## About the code

This project was made with AI assistance. All fixing and code review was done by me ([BlackMirza01](https://github.com/BlackMirza01)).
