# QueueStorm Investigator

QueueStorm helps support teams investigate payment complaints in English, Bangla and Banglish. Agents can check a complaint against stored transactions, record evidence and submit a resolution for review.

[Open the live demo](https://queuestorm.netlify.app/) · [Workspace guide](docs/workspaces.md) · [Deployment guide](docs/hosting.md)

Use synthetic data in the demo. A new customer has no linked payment history. An investigation can report insufficient evidence until an administrator verifies and links the customer's account.

## Current architecture

**Phase 1 is live. Phase 2 is on the `phase-2` branch for testing.** Each organization has its own team, customers and ticket queue. A user can belong to several organizations and hold a different role in each.

```mermaid
flowchart TD
    Browser["Support team · Browser"]
    Web["Netlify · Next.js dashboard"]
    API["Render · FastAPI"]
    Auth["Supabase Auth"]
    DB[("Supabase PostgreSQL")]
    Browser -->|Sign in| Auth
    Browser -->|Dashboard and /api/v1 requests| Web
    Web -->|Forward to /v1 with access token| API
    API -->|Verify identity| Auth
    API -->|SQLAlchemy as qs_runtime over TLS| DB
    Preview["Local dashboard · Phase 2"] -->|Preview or confirm CSV| TestAPI["Local FastAPI"]
    Preview -->|Simulate or investigate| TestAPI
    TestAPI -->|Verify identity| Auth
    TestAPI -->|SQLAlchemy| Test[("Local SQLite · revision 005")]
```

- **Access.** FastAPI verifies the access token and checks organization membership, role and assignment. PostgreSQL applies row-level policies using the identity the API sets for each transaction. Only the backend needs database credentials.
- **Investigation.** The API ranks transactions from the customer's linked account against the complaint. It saves the result and evidence reasons with the ticket. Tickets use stored records. On Phase 2, customers without linked accounts can use imported or simulated payments. CSV evidence always requires human review.
- **Review.** Owners and managers assign tickets. Support agents see only their assigned tickets. The assignee proposes a resolution, then an owner or manager approves it or returns it for changes. Approval updates the ticket without moving money.

| Completed phase | What shipped |
| --- | --- |
| 0 · Investigation API | Account-linked transaction matching, stored results and investigation history |
| 1 · Workspaces | Supabase sign-in, invitations, role-based access, organization isolation, ticket dashboard, internal notes and review |

The hosted database uses Alembic revision `003`. See [how matching works](docs/architecture.md), [Supabase setup](docs/architecture.md#supabase-setup) and [workspace permissions and limits](docs/workspaces.md).

## Phase 2 testing

The `phase-2` branch adds a [payment explorer, CSV imports and simulator](docs/payments.md) for owners and managers. The local launcher upgrades SQLite to revision `005`. Use **Payments → Import CSV → Use sample CSV** to preview three transactions. The simulator also creates demo tickets and separate evaluation labels. The branch has not been merged or deployed.

## Run locally

### Workspace dashboard

Use Python 3.11 or newer and Node.js 24. From the repository root, install dependencies in a fresh checkout.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
(cd apps/web && npm ci)
```

If `apps/web/.env.local` is missing, copy [the example](apps/web/.env.example) there. Set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` for your test project. Keep database credentials out of the frontend.

```bash
.venv/bin/python scripts/dev.py
```

Open [the local dashboard](http://127.0.0.1:3011), sign in and create a workspace. The launcher starts FastAPI on port 8011 and migrates a separate SQLite database, `workspace.sqlite3`. Sign-in and confirmation emails use the configured Supabase project. Workspace data stays local. Stop both servers with Ctrl+C.

### Standalone investigation API

The SQLite demo runs without cloud credentials. It requires only the Python installation steps above. With the virtual environment active and the default development settings, run the following commands from the repository root.

```bash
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

### Local PostgreSQL

Run `docker compose up --build` with Docker Compose. In another terminal run `docker compose exec -e ALLOW_DEMO_SEED=1 -e PYTHONPATH=apps/api api python database/seeds/demo.py` to generate a token. Compose uses a local development password and a persistent volume. Keep the demo seed away from live databases.

## Checks

```bash
python -m pytest -q
ruff check .
ruff format --check .
(cd apps/web && npm run typecheck && npm run build)
```

Python tests use isolated SQLite databases. GitHub Actions checks migrations, role policies and persistence on disposable PostgreSQL. A separate job type-checks and builds the Next.js app.

### Container persistence check

Run `python3 tests/docker_check.py` with Docker running. It builds a temporary Compose project, binds a random loopback port, seeds a synthetic payment, checks authorization and recreates both containers. The saved investigation must still match the original response. Cleanup removes the temporary project's containers, volume and local API image. The development database is separate.
