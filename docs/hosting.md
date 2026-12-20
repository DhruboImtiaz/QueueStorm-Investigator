# Netlify and Render deployment

The browser signs in with Supabase. The Next.js frontend on Netlify forwards authenticated requests from `/api/v1/*` to `/v1/*` on the FastAPI service. Only the API connects to PostgreSQL. Keep local SQLite fixtures off the hosted services.

## 1. Check Supabase

Test the release on an isolated database first. Back up the database and run `alembic upgrade head` as a migration administrator before starting the new API. Confirm that `public.alembic_version` reports `006` for Phase 3. The existing Phase 2 demo stays at `005` until rollout. Revision `004` adds simulations, `005` adds CSV imports and `006` adds case stages, portal access, events and files. Check that the API login is `qs_runtime`, has no RLS bypass and uses the same Supabase project as Auth. See [database setup](architecture.md#supabase-setup).

## 2. Set up the API

The existing Render service deploys automatically from `main`. Apply required migrations before merging. For a new installation, create a Render Blueprint from the repository root using [render.yaml](../render.yaml) on that branch. The blueprint requests a free web service in Frankfurt and disables automatic redeploys. Review the plan before creating it. Supply the three prompted values in Render's environment settings.

| Render variable | Value |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy session pooler URL with the restricted login, encoded password and TLS. Use `postgresql+psycopg://qs_runtime.PROJECT_REF:PASSWORD@POOLER_HOST:5432/postgres?sslmode=require`. |
| `SUPABASE_URL` | Supabase project HTTPS URL |
| `SUPABASE_PUBLISHABLE_KEY` | Publishable key from the same project |

The blueprint sets `ENV=production` and `PORT=8000` to match the existing Dockerfile. Keep administrator credentials off the service. The container starts the API without running migrations.

Copy the assigned Render HTTPS origin. Check that `GET /health` returns 200, `GET /v1/me` without credentials returns 401 and `POST /analyze-ticket` returns 404. Health alone only verifies the process is running.

## 3. Set up the web app

Import the same repository into Netlify using `main`. Use the root [netlify.toml](../netlify.toml) with the base directory `apps/web`, Node 24, `npm run build` and the publish directory `.next`. Leave the Next.js adapter enabled. Set these production build values before building.

| Netlify variable | Value |
| --- | --- |
| `QUEUE_API_URL` | The verified Render HTTPS origin without an API path. Bearer tokens go to this origin. |
| `NEXT_PUBLIC_SUPABASE_URL` | Same project URL as the API |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Same publishable key as the API |

Keep database URLs, passwords and service keys out of Netlify. Set Supabase Auth's site URL to the approved web origin for signup confirmations. Preserve any existing required redirects. Use a separate test project for untrusted previews. Rebuild after changing build settings.

## 4. Test before sharing

Check that the Netlify URL returns 401 for an unauthenticated request to `/api/v1/me`. Check that the [sample CSV](../apps/web/public/sample-payments.csv) is served at `/sample-payments.csv` and that an anonymous request to `/api/v1/organizations/test/transactions` returns 401. Then sign in, try the [sample import and simulation](payments.md) in a test workspace and repeat the [two-user test](workspaces.md#two-user-preview-check) with synthetic data. Check the two organizations, assignment, approval, removal and invitation reuse. Run the [portal and approval walkthrough](cases.md#follow-one-complaint) against a test database and verify revoked access. Existing local test organizations will not appear in the hosted database.

[Render Free](https://render.com/docs/free) can sleep after 15 idle minutes. Its startup can take longer than the [Netlify proxy timeout](https://docs.netlify.com/manage/routing/redirects/rewrites-proxies/). For a demo, open the API health URL first, wait for the JSON response, then sign in. If a save times out, check the refreshed queue before resubmitting. Use an always-on API for real support traffic.

## Rollback

Restore the previous frontend deployment or take the new frontend offline first. Restore the last working API image. If Phase 3 has accepted writes, pause ticket changes before switching back. Phase 2 cannot interpret the new stages or record revision history. Keep revision `006` and reconcile active cases before resuming writes. Never downgrade a populated workspace database without an archive and a reviewed recovery plan.
