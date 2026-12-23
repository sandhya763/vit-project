# SealedPaper: backend foundation

FastAPI, PostgreSQL, SQLAlchemy 2.0, Alembic and WebSockets. Requires Python 3.11+ and PostgreSQL 14+.

> **This foundation has no authentication.** Every endpoint and the event stream are open to anyone
> who can reach the server, including question text. Keep it bound to `127.0.0.1` and use only dummy
> data until the authentication module is plugged in.

## 1. Create a database user

Linux:

```bash
sudo -u postgres createuser --createdb --pwprompt sealedpaper
```

Windows (PowerShell; adjust the version folder):

```powershell
& "C:\Program Files\PostgreSQL\16\bin\createuser.exe" -U postgres --createdb --pwprompt sealedpaper
```

## 2. Install and configure

Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Windows (PowerShell):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first.

Edit `.env`: fill in `DATABASE_URL` and `TEST_DATABASE_URL`. URL-encode special characters in the
password (`@` becomes `%40`).

Optional Docker database instead of step 1: set `DB_USER` and `DB_PASSWORD` in `.env`, use the same
values in both URLs, then run `docker compose up -d`.

## 3. Initialise and run

```bash
python -m scripts.init_db      # creates both databases and applies migrations
uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

- Swagger UI: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/api/v1/health and `/api/v1/health/db`

Run **one worker**. WebSocket connections are held in process memory.

## 4. Try real-time events

Terminal 1 (with the server running):

```bash
python -m scripts.ws_listener
```

Terminal 2: open `/docs` and call `POST /api/v1/demo/publish` with `{"type": "centre.status.changed"}`,
or create any centre. The event appears in terminal 1.

## Testing

```bash
pytest
```

Tests use `TEST_DATABASE_URL` and **erase all data in it**. The database name must contain `test`.

## Migrations

```bash
alembic revision --autogenerate -m "describe change"   # review the file before applying
alembic upgrade head
alembic downgrade -1
```

## Layout

```
app/
  api/          deps.py (integration points), router.py, routes/
  core/         settings, errors, logging
  db/           base classes, sessions
  models/       SQLAlchemy models and status enums
  schemas/      Pydantic request/response contracts
  services/     audited persistence and event publishing
  websocket/    connection manager, message schema, endpoint
  middleware/   request ID, safe error handling
  utils/        shared helpers
  modules/      drop-in modules from other developers
alembic/        migrations
docs/           API_CONTRACT.md
scripts/  tests/
```

## Adding a module

Create `app/modules/<name>/__init__.py`:

```python
from fastapi import APIRouter

from app.api.deps import ActorId, DbSession

router = APIRouter(prefix="/<name>", tags=["<name>"])


@router.get("/ping")
def ping(db: DbSession, actor: ActorId):
    return {"success": True, "data": "pong"}
```

It is mounted under `/api/v1` with no core changes. A `models.py` beside it is picked up by Alembic.

The **authentication module** adds `setup(app)` to the same file:

```python
from app.api.deps import access_guard, get_current_actor_id, websocket_access_guard


def setup(app):
    app.dependency_overrides[access_guard] = require_login             # raise 401/403
    app.dependency_overrides[get_current_actor_id] = current_user_id   # returns user_id
    app.dependency_overrides[websocket_access_guard] = require_ws_login  # raise WebSocketException(1008)
```

It should keep credentials in its own table keyed by `users.user_id`. `access_guard` covers core,
module and demo routes, but not health checks or the docs.

Other modules should change records through `app.services.entities` so that audit entries and
WebSocket events are produced:

```python
from app.schemas.entities import PaperUpdate
from app.services import entities

entities.papers.update(db, paper_id, PaperUpdate(status="sealed"), actor)
```

`update` commits. For custom writes use `app.services.audit.record_audit` in the same transaction,
then `app.services.publisher.publish_event` after committing.

## Scope notes

- Status values are stored and validated, but no transition rules are enforced. Owning modules add them.
- Events are delivered to connected clients only, with no replay. Reload over REST after reconnecting.
- `audit_logs` rejects UPDATE and DELETE through a database trigger. A database owner can still remove
  it, so production should run the app as a non-owner role. Tamper evidence is a separate module's job.
- For production: `ENVIRONMENT=production`, demo endpoints off, docs off, TLS at a reverse proxy, and
  request size and rate limits.
