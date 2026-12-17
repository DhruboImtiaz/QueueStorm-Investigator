CREATE TABLE qs_payment_imports (
    org_id TEXT NOT NULL,
    import_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    created_by TEXT NOT NULL REFERENCES qs_profiles(user_id),
    created_at BIGINT NOT NULL,
    file_name TEXT NOT NULL CHECK (length(file_name) BETWEEN 1 AND 160),
    added INTEGER NOT NULL CHECK (added BETWEEN 1 AND 1000),
    skipped INTEGER NOT NULL CHECK (skipped BETWEEN 0 AND 999),
    PRIMARY KEY (org_id,import_id),
    UNIQUE (org_id,customer_id,import_id),
    FOREIGN KEY (org_id,customer_id) REFERENCES qs_customers(org_id,customer_id)
);
CREATE INDEX qs_import_history ON qs_payment_imports(org_id,created_at);
CREATE TABLE qs_imported_payments (
    org_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    import_id TEXT NOT NULL,
    transaction_id TEXT NOT NULL,
    order_id TEXT,
    gateway TEXT NOT NULL,
    payment_reference TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor BETWEEN 1 AND 999999999999999999),
    currency TEXT NOT NULL CHECK (currency='BDT'),
    counterparty TEXT NOT NULL,
    status TEXT NOT NULL,
    settlement_status TEXT,
    refund_status TEXT,
    PRIMARY KEY (org_id,transaction_id),
    UNIQUE (org_id,gateway,payment_reference),
    FOREIGN KEY (org_id,customer_id,import_id)
        REFERENCES qs_payment_imports(org_id,customer_id,import_id)
);
CREATE INDEX qs_import_customer ON qs_imported_payments(org_id,customer_id,import_id);
CREATE INDEX qs_import_reference ON qs_imported_payments(org_id,payment_reference);
