# QueueStorm Investigator

QueueStorm investigates payment complaints using account records and English, Bangla and Banglish rules. Phase 0 keeps the original sandbox endpoint and adds stored investigations. Use synthetic data while authorization and deployment are under development.

## Run locally

From the repository root with Python 3.11 or newer, create a virtual environment if needed. The SQLite demo requires no cloud credentials.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
alembic upgrade head
PYTHONPATH=apps/api python database/seeds/demo.py
uvicorn app:app --reload
```

Copy the printed demo token. Each seed run rotates it. Open [Swagger UI](http://127.0.0.1:8000/docs), choose **Authorize**, paste the token and run **POST /investigations** with this body.

```json
{"ticket_id":"T1","complaint":"My payment of 250.50 failed, reference PAY-1"}
```

Expect a 201 response with transaction TX-1. **GET /investigations/T1** returns up to 50 results for the same account, newest first. Each submission creates a separate history entry.

| Route | Access | Purpose |
|---|---|---|
| GET /health | Public | Check the API process |
| POST /analyze-ticket | Development only | [Original sandbox](docs/legacy.md) with supplied history, no persistence |
| POST /investigations | Bearer token | Investigate a ticket using stored transactions |
| GET /investigations/{ticket_id} | Bearer token | Read saved responses |

## Local PostgreSQL

Run `docker compose up --build` with Docker Compose. In another terminal run `docker compose exec -e ALLOW_DEMO_SEED=1 -e PYTHONPATH=apps/api api python database/seeds/demo.py` to generate a token. Compose uses a local development password and a persistent volume. Keep the demo seed away from live databases.

## Checks

```bash
python -m pytest -q
ruff check .
ruff format --check .
```

The test suite uses isolated SQLite databases. GitHub Actions also runs migrations and a create/read smoke test on disposable PostgreSQL. See [architecture and deployment limits](docs/architecture.md).

### Container persistence check

Run `python3 tests/docker_check.py` with Docker running. It builds a temporary Compose project, binds a random loopback port, seeds a synthetic payment, checks authorization and recreates both containers. The saved investigation must still match the original response. Cleanup removes the temporary project's containers, volume and local API image. The development database is separate.

### Supabase

The API accepts a Supabase access token in production. Follow [production setup and account assignment](docs/architecture.md#supabase-setup) before enabling it. The Compose file is for local development only.

## Phase 1 workspaces

The Next.js dashboard and FastAPI workspace routes use Supabase Auth. Each signed-in user can create a business or accept an invitation. Membership determines which tickets and team settings they can access.

For a local preview, install the Python development dependencies above and run `npm ci` in `apps/web`. Copy `apps/web/.env.example` to `apps/web/.env.local` and set the Supabase project URL and publishable key. Never put database credentials in this file. From the repository root run

```bash
.venv/bin/python scripts/dev.py
```

Open [QueueStorm](http://127.0.0.1:3011). The launcher uses real Supabase sign-in, local FastAPI on port 8011 and a dedicated SQLite file named `workspace.sqlite3`. Account creation and email confirmation use the configured Supabase Auth project. Workspace records stay on your computer. Stop both servers with Ctrl+C.

See the [workspace guide](docs/workspaces.md) for permissions, invitations, production migration notes and verification.

### Hosting

See [Netlify and Render deployment](docs/hosting.md) for the frontend build, API settings, access checks and rollback. The local development launcher is separate from the hosted setup.
