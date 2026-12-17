CREATE TABLE qs_simulated_payments (
    org_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    transaction_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    gateway TEXT NOT NULL,
    payment_reference TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor BETWEEN 1 AND 999999999999999999),
    currency TEXT NOT NULL CHECK (currency='BDT'),
    counterparty TEXT NOT NULL,
    status TEXT NOT NULL,
    settlement_status TEXT NOT NULL,
    refund_status TEXT NOT NULL,
    PRIMARY KEY (org_id,customer_id,transaction_id),
    UNIQUE (org_id,gateway,payment_reference),
    FOREIGN KEY (org_id,customer_id) REFERENCES qs_customers(org_id,customer_id)
);
CREATE INDEX qs_sim_time ON qs_simulated_payments(org_id,occurred_at);
CREATE TABLE qs_simulation_labels (
    org_id TEXT NOT NULL,
    ticket_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    expected_transaction_id TEXT NOT NULL,
    scenario TEXT NOT NULL,
    created_by TEXT NOT NULL REFERENCES qs_profiles(user_id),
    PRIMARY KEY (org_id,ticket_id),
    FOREIGN KEY (org_id,ticket_id) REFERENCES qs_tickets(org_id,ticket_id),
    FOREIGN KEY (org_id,customer_id,expected_transaction_id)
        REFERENCES qs_simulated_payments(org_id,customer_id,transaction_id)
);
