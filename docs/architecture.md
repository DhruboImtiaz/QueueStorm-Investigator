# Investigation pipeline

The FastAPI application lives in `apps/api`. The root entry point preserves the original Uvicorn command. SQLAlchemy sessions execute parameterized queries. Alembic manages schema revisions under `database/migrations`.

## How the API selects payment history

| Entry point | Account selection | Stored result |
| --- | --- | --- |
| Workspace ticket under `/v1/organizations/{org}/tickets` | FastAPI verifies the user's workspace access and loads the ticket customer's linked account. A customer without an account can have [imported or simulated payments](payments.md). Otherwise the history is empty. | `qs_ticket_investigations` and `qs_evidence` |
| Standalone `/investigations` | A demo token in development or a verified user UUID in production identifies one linked account. | `qs_investigations` |

The [workspace guide](workspaces.md) covers invitation and assignment rules. Both entry points use the same matching engine. Only the development sandbox accepts ad hoc history during an investigation. CSV imports use a separate preview and confirmation flow. The API stores CSV payments in `qs_imported_payments` with an audit entry in `qs_payment_imports`. CSV evidence requires human review even when an exact reference matches.

New workspace, simulator and [customer portal](cases.md) submissions run the investigation in the same transaction as ticket creation. Portal customers receive a limited ticket view. Staff can run the investigation again to record an additional snapshot.

## Matching and storage

1. Resolve the account on the server using the relevant entry point above. Caller-supplied account IDs, history and user-editable metadata cannot establish identity.
2. Load the selected history. For workspace payments, the organization and customer must both match. Simulation labels never enter the ranking. Composite keys scope order links to the account. Gateway and payment reference identify a payment within an account. The demo assumes one currency with two fractional digits. Store integer minor units and compare Decimal amounts.
3. Parse the complaint and rank matches. A transaction, order or payment reference adds 180 points once. Amount adds 50, type 30, time and status 20 each, counterparty 15 and recency 10. Return at most five positive scores with their components.
4. Require at least 30 points and a signal beyond time, recency or status. If the two best scores differ by at most 10, leave the match unset and require human review. These thresholds are initial heuristics.
5. Apply the multilingual keyword baseline, evidence rules, routing and reply safeguards. For stored investigations, sum the returned confidence points, clamp to 0–100 and divide by 100. Contradictions deduct 30 points. Scores below 0.60 require review. Confidence measures rule support and has no statistical calibration. Legacy requests retain their original confidence calculation.
6. Flag possible duplicates only when two successful payments share the amount, type and counterparty within 24 hours and their known order IDs agree. Failed retries alone cannot establish a second charge. A recorded refund or completed settlement flags a discrepancy for review. Summaries identify CSV and simulated evidence.
7. Store the response snapshot with a UUID and UTC timestamp. Workspace tickets retain complaint text in `qs_tickets`. The standalone investigation table omits that text. Use synthetic data because tickets and responses can contain sensitive details.

## Supabase setup

Use a dedicated project. Apply Alembic through revision `007` for Phase 4 as an administrator with permission to create roles. Keep the admin connection out of the running application. Revision 002 creates a PostgreSQL login named `qs_runtime` with no password. Set its password privately in an administrative psql session using `\password qs_runtime`. Never commit a database password or paste it into a chat.

Set `ENV=production`, `DATABASE_URL`, `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` using the example file. Use the restricted role over TLS. Do not use the postgres owner or a Supabase service key. For the session pooler, use the host in the project's Connect panel and the username `qs_runtime.PROJECT_REF`.

For the standalone investigation API, an administrator links each approved user's Supabase Auth UUID to a distinct account. Workspace membership is independent of this link. The following example uses placeholders.

```sql
INSERT INTO public.qs_accounts (account_id, auth_user_id)
VALUES ('YOUR_ACCOUNT_ID', 'YOUR_SUPABASE_USER_UUID');
```

The client signs in with Supabase Auth and passes its access token to FastAPI as `Authorization: Bearer ACCESS_TOKEN`. Missing or invalid tokens return 401. The standalone API returns 403 for unlinked or anonymous users. Production omits the sandbox endpoint. The API never provisions accounts from user metadata.

## Access boundaries

The backend sets `qs.user_id` only for the current transaction after verification. For workspace requests it also sets the verified email and, on scoped routes, the organization. PostgreSQL restricts standalone investigations to the linked account and workspace actions to the permitted organization, role and assignments. The runtime role cannot read token hashes, edit source transactions or modify previous investigations. The runtime cannot query the original account order tables. [Reconciliation](reconciliation.md) uses separate workspace exports and manager-only reports. Its worker binds the uploader identity and checks current membership before reading pending inputs. Supabase Data API roles receive no grants on these tables. Keep the runtime password server-side because the server is trusted to set the session identity.

The CI container test runs `tests/policies.sql` and `tests/workspace_policies.sql` in a rolled-back transaction. It checks missing identity, permitted access, cross-account denial and immutability. The local SQLite demo only exercises the development path. Large histories, data retention, score calibration and support for multiple currencies remain future work.
