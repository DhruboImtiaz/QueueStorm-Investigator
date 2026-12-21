CREATE TABLE qs_portal_access (
    access_id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    email TEXT NOT NULL,
    UNIQUE(org_id,email),
    UNIQUE(org_id,customer_id),
    FOREIGN KEY(org_id,customer_id) REFERENCES qs_customers(org_id,customer_id)
);
ALTER TABLE qs_tickets ADD COLUMN requester TEXT;
ALTER TABLE qs_tickets ADD COLUMN portal_id TEXT;
ALTER TABLE qs_tickets ADD COLUMN stage TEXT CHECK (
    stage IS NULL OR (stage IN ('awaiting_customer','escalated') AND status='assigned')
    OR (stage='closed' AND status='resolved') OR (stage='reopened' AND status='open')
);
ALTER TABLE qs_tickets ADD COLUMN revision INTEGER NOT NULL DEFAULT 0;
ALTER TABLE qs_tickets ADD COLUMN reopened_at BIGINT;
CREATE INDEX qs_portal_tickets ON qs_tickets(org_id,portal_id,requester,created_at);
CREATE INDEX qs_recent_results ON qs_ticket_investigations(org_id,ticket_id,created_at);

CREATE TABLE qs_case_events (
    org_id TEXT NOT NULL,
    ticket_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    previous_state TEXT,
    next_state TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at BIGINT NOT NULL,
    PRIMARY KEY(org_id,ticket_id,revision),
    FOREIGN KEY(org_id,ticket_id) REFERENCES qs_tickets(org_id,ticket_id)
);
CREATE TABLE qs_case_files (
    org_id TEXT NOT NULL,
    ticket_id TEXT NOT NULL,
    slot INTEGER NOT NULL CHECK(slot BETWEEN 1 AND 10),
    author TEXT NOT NULL,
    audience TEXT NOT NULL CHECK(audience IN ('internal','customer')),
    file_name TEXT NOT NULL,
    content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 699052),
    created_at BIGINT NOT NULL,
    PRIMARY KEY(org_id,ticket_id,slot),
    FOREIGN KEY(org_id,ticket_id) REFERENCES qs_tickets(org_id,ticket_id)
);
