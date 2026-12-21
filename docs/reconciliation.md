# Payment reconciliation

Owners and managers can open **Reconciliation** in the sidebar or quick search. Use synthetic data. A comparison creates an independent workspace report. It never posts payments, changes balances, issues refunds or imports a customer ledger.

## Try the sample

1. Select **Run sample**. If a report is already open, select **New comparison** first.
2. The eight payments total BDT 6,300.50. Two pass every check. The unmatched value is BDT 3,850.50, with BDT 950.50 outstanding across settlements and BDT 850.00 in potential excess charges.
3. Inspect `TX-408` to see two possible orders. The engine leaves the choice to a reviewer. Enter your findings in the note. **Save review** records a final decision for this report without changing the match or the totals.
4. Open `TX-402`, choose **Create investigation ticket** and write a note. Choose an existing workspace customer only after checking the identity, or use the new customer option. The ticket includes the note and discrepancy evidence. Agents assigned to the ticket can read that evidence. The full report stays private to managers and owners.
5. Return to **Reviewed** to reopen the linked ticket. Each discrepancy supports one final review. A second submission cannot create a duplicate case. **Export all CSV** downloads all rows with issues, decisions and ticket IDs, regardless of filters.

The normal investigation uses that customer's stored payment history. A new customer can have no matching ledger evidence. Verify the original source before approving any resolution.

## CSV files

Use the downloadable templates below. Keep each file within 1 MiB and 1,000 data rows. Supply UTF-8, a header row, positive BDT amounts with up to ten whole digits and two decimals, and ISO 8601 timestamps with an offset. IDs are case-sensitive. Each file must have unique primary IDs. Keep separate charges as separate transaction IDs even if their references match.

| File | Required columns | Status values |
| --- | --- | --- |
| [Orders](../apps/web/public/reconcile-orders.csv) | `order_id,customer_id,amount,status,occurred_at` | paid, confirmed, pending, cancelled, refunded |
| [Payments](../apps/web/public/reconcile-payments.csv) | `transaction_id,gateway,amount,status,occurred_at` | success, completed, pending, failed, declined, reversed, refunded |
| [Settlements](../apps/web/public/reconcile-settlements.csv) (optional) | `transaction_id,amount,status` | settled, pending, failed |

Include `payment_reference` on both exports and `order_id` or `customer_id` on payments when available. Optional payment fields include `refund_status`, `settlement_status` and `kind` (payment or merchant_payment). A supplied currency must be BDT. A settlement file takes precedence over inline settlement status. Use one gross settlement record per transaction. Fees and multi-currency conversion are outside this comparison.

## Matching and metrics

The engine checks exact references and then exact order IDs. Conflicting matches and repeated order references require review. Among remaining records a customer, amount and timestamp within 24 hours must uniquely identify a pair in both directions. Unlinked orders and orphan settlement records are shown separately. Multiple successful charges on one order trigger a possible duplicate warning, including split payments that may be intentional.

- **Total charged** sums success and completed payments using integer poisha. Refund flags are reviewed separately. This is a gross value.
- **Matched** sums charges passing all available checks. **Unmatched** is the remaining charged value, including flagged linked payments. Orphan orders and settlement rows never inflate either amount.
- **Payments matched** counts issue-free payment rows divided by all payment rows. Gateway counts include each flagged payment once.
- **Outstanding settlements** adds missing, pending or failed charge amounts and positive settlement shortfalls. Without a settlement file only inline statuses are checked. A dash indicates no settlement coverage.
- **Potential excess** adds positive differences between successful charges and the expected total for each linked order, once per order. Outstanding and excess values can overlap.

## Background processing

The API commits validated inputs before starting a background task. Completed and failed runs discard inputs. Reports and review notes persist in the workspace. Only the uploader can retry a queued run after one minute. A worker rechecks membership before reading data. If access has been revoked, a current manager can submit a fresh run.

For an optional dedicated worker, set the same private `REDIS_URL`, `DATABASE_URL` and `ENV` on the API and worker. Use the restricted `qs_runtime` database role for PostgreSQL and a private TLS broker for hosted use. Start the worker from the repository root with the Python environment activated and revision `007` applied.

```bash
PYTHONPATH=.:apps/api python -m celery -A reconciliation_worker:celery worker --loglevel=INFO --concurrency=1
```

Redis receives workspace, run and uploader IDs only. If publishing fails, the API tries local processing. If publishing succeeds but the worker is down, the job stays queued. Restore the worker before retrying. Leave `REDIS_URL` unset to use the default in-process mode. For the local dashboard, the database is `sqlite:///workspace.sqlite3` in development mode.
