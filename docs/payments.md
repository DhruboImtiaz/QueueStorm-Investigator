# Phase 2 payment preview

Use a local or disposable test workspace. This branch requires Alembic revision `004`. The [local launcher](../README.md#workspace-dashboard) applies it to SQLite. Keep the live Phase 1 installation on revision `003` until rollout.

## Try a duplicate charge

1. As an owner or manager, open **Payments** and choose **Simulate payments**.
2. Choose **Duplicate charge**, keep the amount at BDT 250.50 and create one demo ticket. The simulator saves a new customer, an open ticket and two payments in one database transaction. Each payment has a distinct reference for the same order.
3. Expand either payment to inspect its order, timestamp, customer ID and settlement details. Search by reference or select the customer to narrow the list.
4. Open the generated ticket from its ID. Run the investigation. The reference in the complaint identifies the second charge. Assign it to an agent to test the regular review workflow.

Simulated cases persist in the workspace. Use 1–20 tickets per batch. Each ticket gets a new demo customer. The scenarios cover successful and failed payments, duplicate charges, missing confirmation, delayed refunds, gateway outages, settlement delays and suspicious transfers. These are synthetic examples. They do not call a provider or move funds. Every complaint currently includes a reference, so the examples test matching mechanics and cannot measure accuracy on real complaints.

## Data and access

| Route under `/v1/organizations/{org}` | Access | Behavior |
| --- | --- | --- |
| `GET /transactions` | Owner or manager | Search with `q`, filter by `customer_id`, and page by `offset` in steps of 25. |
| `POST /simulations` | Owner or manager | Send a scenario, amount and optional count. Returns customer and ticket IDs plus payment counts. |
| `POST /tickets/{tid}/investigate` | Owner, manager or assigned agent | Match only the customer's stored evidence. |

The explorer labels sources separately. Original account transactions do not store currency, settlement or refund status. The explorer leaves those fields unspecified. A verified account always takes precedence. Without one, the matcher can read only the corresponding organization's and customer's rows in `qs_simulated_payments`. The standalone API continues to use account records exclusively.

The simulator stores the scenario and expected transaction ID in `qs_simulation_labels`. The matcher never reads this table. PostgreSQL blocks agent access to labels and limits synthetic payment visibility to customers on assigned tickets. Neither endpoint accepts a caller-supplied payment history or account ID. CSV preview, validation, duplicate handling and import history are still planned.

Run `.venv/bin/python -m pytest -q` for SQLite integration tests. The [PostgreSQL policy checks](../tests/workspace_policies.sql) run through the disposable Docker check in CI. Downgrade refuses to drop populated simulation tables.
