CREATE TABLE qs_reconciliations (
    org_id TEXT NOT NULL REFERENCES qs_organizations(org_id),
    run_id TEXT NOT NULL,
    created_by TEXT NOT NULL REFERENCES qs_profiles(user_id),
    created_at BIGINT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('queued','complete','failed')),
    inputs TEXT,
    report TEXT,
    PRIMARY KEY (org_id,run_id),
    CHECK ((status='queued')=(inputs IS NOT NULL)),
    CHECK ((status='complete')=(report IS NOT NULL))
);
CREATE INDEX qs_recent_runs ON qs_reconciliations(org_id,created_at DESC);
CREATE TABLE qs_reconciliation_reviews (
    org_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    row_id INTEGER NOT NULL,
    reviewed_by TEXT NOT NULL REFERENCES qs_profiles(user_id),
    reviewed_at BIGINT NOT NULL,
    note TEXT NOT NULL,
    ticket_id TEXT,
    PRIMARY KEY(org_id,run_id,row_id),
    FOREIGN KEY(org_id,run_id) REFERENCES qs_reconciliations(org_id,run_id),
    FOREIGN KEY(org_id,ticket_id) REFERENCES qs_tickets(org_id,ticket_id)
);
