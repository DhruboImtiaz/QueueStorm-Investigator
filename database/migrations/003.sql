CREATE TABLE qs_profiles (
    user_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL CHECK(length(display_name) BETWEEN 1 AND 80)
);
CREATE TABLE qs_organizations (
    org_id TEXT PRIMARY KEY,
    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 80),
    owner_id TEXT NOT NULL REFERENCES qs_profiles(user_id),
    created_at BIGINT NOT NULL
);
CREATE INDEX qs_org_owner ON qs_organizations(owner_id);
CREATE TABLE qs_memberships (
    org_id TEXT NOT NULL REFERENCES qs_organizations(org_id),
    user_id TEXT NOT NULL REFERENCES qs_profiles(user_id),
    role TEXT NOT NULL CHECK(role IN ('owner','manager','agent')),
    PRIMARY KEY(org_id,user_id)
);
CREATE UNIQUE INDEX qs_single_owner ON qs_memberships(org_id) WHERE role='owner';
CREATE INDEX qs_user_orgs ON qs_memberships(user_id,org_id);
CREATE TABLE qs_invitations (
    invite_id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL REFERENCES qs_organizations(org_id),
    email TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('manager','agent')),
    token_hash TEXT NOT NULL UNIQUE,
    expires_at BIGINT NOT NULL,
    accepted_by TEXT REFERENCES qs_profiles(user_id)
);
CREATE UNIQUE INDEX qs_pending_email ON qs_invitations(org_id,email) WHERE accepted_by IS NULL;
CREATE INDEX qs_accepted_by ON qs_invitations(accepted_by);
CREATE TABLE qs_customers (
    org_id TEXT NOT NULL REFERENCES qs_organizations(org_id),
    customer_id TEXT NOT NULL,
    name TEXT NOT NULL,
    account_id TEXT UNIQUE REFERENCES qs_accounts(account_id),
    PRIMARY KEY(org_id,customer_id)
);
CREATE TABLE qs_tickets (
    org_id TEXT NOT NULL,
    ticket_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    complaint TEXT NOT NULL,
    assignee TEXT,
    status TEXT NOT NULL CHECK(status IN ('open','assigned','review','resolved')),
    resolution TEXT,
    created_at BIGINT NOT NULL,
    PRIMARY KEY(org_id,ticket_id),
    FOREIGN KEY(org_id,customer_id) REFERENCES qs_customers(org_id,customer_id),
    FOREIGN KEY(org_id,assignee) REFERENCES qs_memberships(org_id,user_id),
    CHECK (status='resolved' OR (status='open') = (assignee IS NULL)),
    CHECK ((status IN ('review','resolved')) = (resolution IS NOT NULL))
);
CREATE INDEX qs_assigned ON qs_tickets(org_id,assignee,created_at);
CREATE INDEX qs_customer_tickets ON qs_tickets(org_id,customer_id);
CREATE TABLE qs_ticket_investigations (
    org_id TEXT NOT NULL,
    ticket_id TEXT NOT NULL,
    investigation_id TEXT NOT NULL,
    investigator TEXT NOT NULL REFERENCES qs_profiles(user_id),
    result_json TEXT NOT NULL,
    created_at BIGINT NOT NULL,
    PRIMARY KEY(org_id,ticket_id,investigation_id),
    FOREIGN KEY(org_id,ticket_id) REFERENCES qs_tickets(org_id,ticket_id)
);
CREATE TABLE qs_evidence (
    org_id TEXT NOT NULL,
    ticket_id TEXT NOT NULL,
    investigation_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY(org_id,ticket_id,investigation_id,reason),
    FOREIGN KEY(org_id,ticket_id,investigation_id) REFERENCES qs_ticket_investigations(org_id,ticket_id,investigation_id)
);
CREATE TABLE qs_comments (
    org_id TEXT NOT NULL,
    ticket_id TEXT NOT NULL,
    comment_id TEXT NOT NULL,
    author TEXT NOT NULL REFERENCES qs_profiles(user_id),
    body TEXT NOT NULL,
    created_at BIGINT NOT NULL,
    PRIMARY KEY(org_id,ticket_id,comment_id),
    FOREIGN KEY(org_id,ticket_id) REFERENCES qs_tickets(org_id,ticket_id)
);
CREATE TABLE qs_incidents (
    org_id TEXT NOT NULL REFERENCES qs_organizations(org_id),
    incident_id TEXT NOT NULL,
    title TEXT NOT NULL,
    PRIMARY KEY(org_id,incident_id)
);
CREATE TABLE qs_incident_tickets (
    org_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    ticket_id TEXT NOT NULL,
    PRIMARY KEY(org_id,incident_id,ticket_id),
    FOREIGN KEY(org_id,incident_id) REFERENCES qs_incidents(org_id,incident_id),
    FOREIGN KEY(org_id,ticket_id) REFERENCES qs_tickets(org_id,ticket_id)
);
