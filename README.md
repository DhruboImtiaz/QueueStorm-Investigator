# QueueStorm Investigator

QueueStorm helps support teams investigate payment complaints in English, Bangla and Banglish. Agents can check a complaint against stored transactions, record evidence and submit a resolution for review.

[Open the live demo](https://queuestorm.netlify.app/) · [Workspace guide](docs/workspaces.md) · [Case guide](docs/cases.md) · [Payment guide](docs/payments.md) · [Reconciliation guide](docs/reconciliation.md) · [Deployment guide](docs/hosting.md)

Use synthetic data in the demo. To try an investigation, create a workspace, open **Payments → Simulate payments** and choose **Duplicate charge**. Open the generated ticket and review the investigation. The complaint references the second of two successful payments for one order.

## Current architecture

**Phase 4 adds payment reconciliation.** This diagram describes the Phase 4 branch and its deployment targets. Each organization has its own customers, tickets and payment history. A team member can have different roles across organizations.

```mermaid
flowchart TD
    Browser["Staff or customer"] -->|Sign in| Auth["Supabase Auth"]
    Browser -->|Dashboard or portal| Web["Netlify · Next.js"]
    Web -->|Display preferences and saved filters| Local[("Browser storage")]
    Web -->|Access token and /v1| API["Render · FastAPI"]
    API -->|Verify user| Auth
    API -->|Check workspace and role| Payments["Explorer, CSV imports and simulator"]
    API -->|Check membership and assignment| Engine["Investigation and review"]
    API -->|Verify email and grant| Portal["Customer complaints"]
    Portal -->|Automatic investigation on intake| Engine
    API -->|Owner or manager| Compare["CSV validation and discrepancy review"]
    Compare -->|Default background task| Worker["Reconciliation engine"]
    Compare -->|Optional job IDs| Broker["Redis"]
    Broker -->|Celery worker| Worker
    Compare -->|Create ticket| Engine
    subgraph Storage["Supabase PostgreSQL · revision 007 · row-level security"]
        Runs[("Pending inputs, reports and reviews")]
        Tickets[("Customers, tickets and investigation snapshots")]
        Cases[("Portal grants, attachments and case events")]
        Verified[("Linked account transactions")]
        Imported[("CSV payments and import history")]
        Demo[("Simulated payments")]
        Labels[("Evaluation labels")]
    end
    Compare -->|Submit, read and review| Runs
    Worker -->|Replace inputs with report| Runs
    Payments -->|Simulate ticket intake| Engine
    Portal -->|Own submissions and replies| Cases
    Engine -->|Evidence and decisions| Cases
    Cases -->|Approval times for visible tickets| Engine
    Payments -->|Read| Verified
    Payments -->|Preview then commit| Imported
    Payments -->|Generate| Demo
    Payments -->|Record expected matches| Labels
    Engine -->|Read ticket and save results| Tickets
    Engine -->|Linked account| Verified
    Engine -->|Unlinked customer| Imported
    Engine -->|Unlinked customer| Demo
```

- **Access.** FastAPI verifies the Supabase token and checks membership, role and ticket assignment. SQLAlchemy connects over TLS as `qs_runtime`. PostgreSQL applies row-level policies using the identity and workspace set for the current transaction.
- **Payments.** Owners and managers search stored payments, preview one customer's BDT export or generate demo cases. Confirmation revalidates a CSV and saves the batch and new payments together. The API discards the raw file. Simulations store expected matches separately from the evidence used for investigation.
- **Reconciliation.** Owners and managers compare order and payment CSVs with optional settlements. The API stores validated records until processing finishes. A background task or a Celery worker rechecks the uploader’s access and saves a report. A reviewer can record a decision or open one investigation per discrepancy. Comparison files stay separate from the payment ledger. See [matching and metrics](docs/reconciliation.md#matching-and-metrics).
- **Investigation.** A linked account takes precedence. Otherwise the matcher uses that customer's imported or simulated records in the workspace. It ranks candidates and saves a result snapshot and reason codes. CSV evidence always requires human review. The standalone API uses only linked account transactions.
- **Case workspace.** New tickets run an investigation automatically. Staff see the customer, previous visible cases, payment timeline, evidence, routing, confidence breakdown and resolution deadline. Agents work on their assignments. An owner or manager reviews the proposal. Decisions record who acted, the reason and the previous state. Approval moves no money.
- **Dashboard and navigation.** The API returns approval timestamps for up to 100 recent tickets visible to the user. The dashboard groups openings and approvals by local date and calculates SLA health from active deadlines. Quick search uses the same visible queue and role-based navigation. The browser stores display preferences and scopes saved ticket filters to the account and workspace. See [workspace controls](docs/workspaces.md#workspace-controls).
- **Customer portal.** An owner grants access for a confirmed email and a workspace customer. The requester can submit a complaint with a reference, attach documents, reply, track progress and reopen an unresolved case. The API keeps internal notes and review reasons private. See the [case walkthrough](docs/cases.md#follow-one-complaint).

| Completed phase | Implementation |
| --- | --- |
| 0 · Investigation API | Account-linked matching, stored results and investigation history |
| 1 · Workspaces | Sign-in, invitations, organization isolation, assignments, notes and review |
| 2 · Payments | Transaction search, CSV mapping and validation, duplicate checks, import history, payment simulation and evidence source labels |
| 3 · Investigation and resolution | Automatic triage, case workspace, deadlines, private evidence, approval history, queue analytics and customer portal |
| 4 · Payment reconciliation (branch) | CSV comparison, gateway breakdowns, manual review, ticket creation, CSV reports and optional Redis jobs |

**Deployment.** The hosted dashboard and API track `main`. Phase 3 uses revision `006`. The Phase 4 branch requires revision `007` before rollout. The existing hosting configuration uses in-process jobs unless a private broker and worker are configured. Apply migrations before merging changes that depend on them. The local launcher migrates a separate SQLite database. See the [deployment checks](docs/hosting.md#4-test-before-sharing), [matching rules](docs/architecture.md), [Supabase setup](docs/architecture.md#supabase-setup) and [workspace permissions](docs/workspaces.md).

## Try reconciliation on Phase 4

Open **Reconciliation → Run sample** as an owner or manager. Inspect `TX-402`, enter a review note and choose **Create investigation ticket**. Open **Reviewed** to revisit the ticket or **Export all CSV** to save the full report. See the [sample results and CSV requirements](docs/reconciliation.md).

## Try a CSV investigation

Open **Payments → Import CSV → Use sample CSV**. Preview the three payments, confirm the import and create a ticket for the same customer with “Payment failed for BDT 250.50, reference PAY-101.” Expect `TX-101` and a reminder to check the provider record. See the [payment guide](docs/payments.md) for the file format and replay rules.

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
(cd apps/web && npm test && npm run typecheck && npm run build)
```

Local Python tests use isolated SQLite databases. GitHub Actions also exercises the workspace API as `qs_runtime` on disposable PostgreSQL and checks migrations, row policies and Docker persistence. CI also runs a real Celery worker against disposable Redis. The web job tests file handling, checks types, builds Next.js and exercises the comparison workflow in Chrome with test-only authentication and an isolated SQLite API.

### Container persistence check

Run `python3 tests/docker_check.py` with Docker running. It builds a temporary Compose project, binds a random loopback port, seeds a synthetic payment, checks authorization and recreates both containers. The saved investigation must still match the original response. Cleanup removes the temporary project's containers, volume and local API image. The development database is separate.
