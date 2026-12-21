# Payment explorer, imports and simulations

Use synthetic data in a test workspace. Payments start at Alembic revision `005`. The [Phase 3 case workflow](cases.md) requires `006`. The [local launcher](../README.md#workspace-dashboard) applies it to SQLite.

## Import a synthetic CSV

1. Open **Payments → Import CSV** as an owner or manager. Choose **Use sample CSV** or upload the [three-payment template](../apps/web/public/sample-payments.csv).
2. Select an existing customer or enter a new name. Each file must belong to one customer. Linked accounts and simulator customers are excluded. If the file contains a `customer_id` column, every row must match the selected workspace customer ID.
3. Open **Match CSV columns** to map differently named fields. Each source column can be used once. Preview the first five new payments, check the customer and review counts for the full file.
4. Correct invalid rows before importing. The downloadable text report lists affected line numbers. The API rechecks the preview before saving and commits the customer, batch and payments together. It retains normalized payments, filename and import metadata. It discards the raw file.
5. Open **History** to check the importer, time, customer and counts. Reuse the original customer for repeat uploads. An exact repeat skips all payments and creates no extra batch. Changing a record while keeping its transaction ID or gateway and reference blocks the file. Both keys are unique within a workspace's CSV records.
6. Create a ticket for the sample customer with the complaint “Payment failed for BDT 250.50, reference PAY-101.” Review the automatic investigation. Expect TX-101 and a warning to verify the provider record.

Use UTF-8, comma-separated fields and a header. The limit is 1 MiB, 40 columns and 1,000 rows. The importer supports BDT with positive amounts and up to two decimal places. Give timestamps an explicit UTC offset or Z. The importer converts times to UTC.

| Fields | Values |
| --- | --- |
| Required | `transaction_id`, `payment_reference`, `gateway`, `occurred_at`, `amount`, `currency`, `counterparty`, `status` |
| Optional | `order_id`, `kind` (defaults to payment), `settlement_status`, `refund_status` |
| Payment status | success, pending, failed, declined, completed, reversed, refunded |
| Kind | payment, merchant_payment, transfer, cash_in, cash_out, refund |
| Settlement status | settled, pending, failed, not_applicable |
| Refund status | none, pending, completed, failed, partial, refunded |

## Try a duplicate charge

1. As an owner or manager, open **Payments** and choose **Simulate payments**.
2. Choose **Duplicate charge**, keep the amount at BDT 250.50 and create one demo ticket. The simulator saves a new customer, an open ticket and two payments in one database transaction. Each payment has a distinct reference for the same order.
3. Expand either payment to inspect its order, timestamp, customer ID and settlement details. Search by reference or select the customer to narrow the list.
4. Open the generated ticket from its ID. Review the automatic investigation. The reference in the complaint identifies the second charge. Assign it to an agent to test the regular review workflow.

Simulated cases persist in the workspace. Use 1–20 tickets per batch. Each ticket gets a new demo customer. The scenarios cover successful and failed payments, duplicate charges, missing confirmation, delayed refunds, gateway outages, settlement delays and suspicious transfers. These are synthetic examples. They do not call a provider or move funds. Every complaint currently includes a reference, so the examples test matching mechanics and cannot measure accuracy on real complaints.

## Data and access

| Route under `/v1/organizations/{org}` | Access | Behavior |
| --- | --- | --- |
| `GET /transactions` | Owner or manager | Search with `q`, filter by `customer_id`, and page by `offset` in steps of 25. |
| `POST /imports/columns` | Owner or manager | Read column names and suggest field mappings. |
| `POST /imports/preview` | Owner or manager | Validate rows and return a preview ID without writing data. |
| `POST /imports` | Owner or manager | Recheck the preview ID, mapping, customer and rows before saving. |
| `GET /imports` | Owner or manager | List completed batches, ten at a time using `offset`. |
| `POST /simulations` | Owner or manager | Send a scenario, amount and optional count. Returns customer and ticket IDs plus payment counts. |
| `POST /tickets/{tid}/investigate` | Owner, manager or assigned agent | Match only the customer's stored evidence. |

The explorer labels sources separately. Original account transactions do not store currency, settlement or refund status. The explorer leaves those fields unspecified. A verified account always takes precedence. Without one, the matcher can read only the corresponding organization's and customer's rows in `qs_simulated_payments` or `qs_imported_payments`. The standalone API continues to use account records exclusively.

The simulator stores the scenario and expected transaction ID in `qs_simulation_labels`. The matcher never reads this table. PostgreSQL blocks agent access to labels and limits synthetic payment visibility to customers on assigned tickets. Agents cannot access import history. The matcher and simulator reject caller-supplied histories and account IDs.

Run `.venv/bin/python -m pytest -q` for SQLite integration tests. The [PostgreSQL policy checks](../tests/workspace_policies.sql) run through the disposable Docker check in CI. Downgrade refuses to drop populated simulation or import tables.
