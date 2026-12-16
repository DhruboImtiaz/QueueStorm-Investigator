CREATE TABLE qs_accounts (
    account_id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE
);
CREATE TABLE qs_orders (
    account_id TEXT NOT NULL REFERENCES qs_accounts(account_id),
    order_id TEXT NOT NULL,
    PRIMARY KEY (account_id, order_id)
);
CREATE TABLE qs_transactions (
    account_id TEXT NOT NULL REFERENCES qs_accounts(account_id),
    transaction_id TEXT NOT NULL,
    order_id TEXT,
    gateway TEXT NOT NULL,
    payment_reference TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor BETWEEN 0 AND 999999999999999999),
    counterparty TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (account_id, transaction_id),
    UNIQUE (account_id, gateway, payment_reference),
    FOREIGN KEY (account_id, order_id) REFERENCES qs_orders(account_id, order_id)
);
CREATE TABLE qs_investigations (
    investigation_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES qs_accounts(account_id),
    ticket_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    result_json TEXT NOT NULL
);
CREATE INDEX qs_history ON qs_investigations(account_id, ticket_id, created_at);
