CREATE SCHEMA qs_private;
REVOKE ALL ON SCHEMA qs_private FROM PUBLIC;
GRANT USAGE ON SCHEMA qs_private TO qs_runtime;
CREATE FUNCTION qs_private.uid() RETURNS text LANGUAGE sql STABLE
    SET search_path = '' AS $$ SELECT nullif(current_setting('qs.user_id',true),'') $$;
-- The policy helper reads only the caller's role and avoids recursive membership policies.
CREATE FUNCTION qs_private.member_role(target text) RETURNS text LANGUAGE sql STABLE
    SECURITY DEFINER SET search_path = '' AS $$
    SELECT role FROM public.qs_memberships
    WHERE org_id=target AND user_id=qs_private.uid()
$$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA qs_private FROM PUBLIC;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA qs_private TO qs_runtime;

DO $$
DECLARE t text; client text;
BEGIN
    FOREACH t IN ARRAY ARRAY['qs_profiles','qs_organizations','qs_memberships','qs_invitations',
        'qs_customers','qs_tickets','qs_ticket_investigations','qs_evidence','qs_comments',
        'qs_incidents','qs_incident_tickets'] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC',t);
        FOREACH client IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
            IF EXISTS (SELECT FROM pg_roles WHERE rolname=client) THEN
                EXECUTE format('REVOKE ALL ON public.%I FROM %I',t,client);
            END IF;
        END LOOP;
    END LOOP;
END $$;

GRANT SELECT, INSERT ON qs_profiles,qs_organizations,qs_memberships,qs_invitations,
    qs_customers,qs_tickets,qs_ticket_investigations,qs_evidence,qs_comments TO qs_runtime;
GRANT UPDATE(display_name) ON qs_profiles TO qs_runtime;
GRANT UPDATE(name) ON qs_organizations TO qs_runtime;
GRANT UPDATE(role), DELETE ON qs_memberships TO qs_runtime;
GRANT UPDATE(accepted_by), DELETE ON qs_invitations TO qs_runtime;
GRANT UPDATE(status,resolution,assignee) ON qs_tickets TO qs_runtime;

CREATE POLICY profile_read ON qs_profiles FOR SELECT TO qs_runtime USING (
    user_id=qs_private.uid() OR user_id IN (SELECT user_id FROM qs_memberships)
);
CREATE POLICY profile_write ON qs_profiles FOR INSERT TO qs_runtime WITH CHECK (user_id=qs_private.uid());
CREATE POLICY profile_edit ON qs_profiles FOR UPDATE TO qs_runtime USING (user_id=qs_private.uid());

CREATE POLICY org_read ON qs_organizations FOR SELECT TO qs_runtime USING (
    owner_id=qs_private.uid() OR qs_private.member_role(org_id) IS NOT NULL);
CREATE POLICY org_create ON qs_organizations FOR INSERT TO qs_runtime WITH CHECK (owner_id=qs_private.uid());
CREATE POLICY org_rename ON qs_organizations FOR UPDATE TO qs_runtime USING (owner_id=qs_private.uid());

CREATE POLICY invite_view ON qs_invitations FOR SELECT TO qs_runtime USING (
    qs_private.member_role(org_id)='owner' OR
    (email=current_setting('qs.email',true) AND token_hash=current_setting('qs.invite',true)));
CREATE POLICY invite_create ON qs_invitations FOR INSERT TO qs_runtime
    WITH CHECK (qs_private.member_role(org_id)='owner' AND accepted_by IS NULL);
CREATE POLICY invite_revoke ON qs_invitations FOR DELETE TO qs_runtime
    USING (qs_private.member_role(org_id)='owner' AND accepted_by IS NULL);
CREATE POLICY invite_accept ON qs_invitations FOR UPDATE TO qs_runtime
    USING (accepted_by IS NULL AND email=current_setting('qs.email',true)
        AND token_hash=current_setting('qs.invite',true) AND expires_at>extract(epoch from now()))
    WITH CHECK (accepted_by=qs_private.uid());

CREATE POLICY members_read ON qs_memberships FOR SELECT TO qs_runtime USING (qs_private.member_role(org_id) IS NOT NULL);
CREATE POLICY members_join ON qs_memberships FOR INSERT TO qs_runtime WITH CHECK (
    user_id=qs_private.uid() AND (
        (role='owner' AND org_id IN (SELECT org_id FROM qs_organizations WHERE owner_id=qs_private.uid()))
        OR EXISTS (SELECT FROM qs_invitations i WHERE i.org_id=qs_memberships.org_id
            AND i.role=qs_memberships.role AND i.accepted_by IS NULL
            AND i.email=current_setting('qs.email',true)
            AND i.token_hash=current_setting('qs.invite',true) AND i.expires_at>extract(epoch from now()))
    )
);
CREATE POLICY members_edit ON qs_memberships FOR UPDATE TO qs_runtime
    USING (role<>'owner' AND qs_private.member_role(org_id)='owner')
    WITH CHECK (role<>'owner' AND qs_private.member_role(org_id)='owner');
CREATE POLICY members_remove ON qs_memberships FOR DELETE TO qs_runtime
    USING (role<>'owner' AND qs_private.member_role(org_id)='owner');

CREATE POLICY tickets_view ON qs_tickets FOR SELECT TO qs_runtime USING (
    qs_private.member_role(org_id) IN ('owner','manager') OR
    (qs_private.member_role(org_id)='agent' AND assignee=qs_private.uid()));
CREATE POLICY tickets_new ON qs_tickets FOR INSERT TO qs_runtime
    WITH CHECK (qs_private.member_role(org_id) IN ('owner','manager'));
CREATE POLICY tickets_manage ON qs_tickets FOR UPDATE TO qs_runtime
    USING (qs_private.member_role(org_id) IN ('owner','manager'));
CREATE POLICY tickets_submit ON qs_tickets FOR UPDATE TO qs_runtime
    USING (qs_private.member_role(org_id)='agent' AND assignee=qs_private.uid() AND status='assigned')
    WITH CHECK (assignee=qs_private.uid() AND status='review');
CREATE POLICY customer_view ON qs_customers FOR SELECT TO qs_runtime USING (
    qs_private.member_role(org_id) IN ('owner','manager') OR EXISTS (
        SELECT FROM qs_tickets t WHERE t.org_id=qs_customers.org_id AND t.customer_id=qs_customers.customer_id));
CREATE POLICY customer_new ON qs_customers FOR INSERT TO qs_runtime
    WITH CHECK (qs_private.member_role(org_id) IN ('owner','manager') AND account_id IS NULL);
CREATE POLICY workspace_source ON qs_transactions FOR SELECT TO qs_runtime USING (
    account_id IN (SELECT account_id FROM qs_customers WHERE org_id=current_setting('qs.org_id',true)));
CREATE POLICY investigation_access ON qs_ticket_investigations TO qs_runtime USING (
    (org_id,ticket_id) IN (SELECT org_id,ticket_id FROM qs_tickets))
    WITH CHECK (investigator=qs_private.uid() AND (org_id,ticket_id) IN (SELECT org_id,ticket_id FROM qs_tickets));
CREATE POLICY evidence_access ON qs_evidence TO qs_runtime USING (
    (org_id,ticket_id) IN (SELECT org_id,ticket_id FROM qs_tickets));
CREATE POLICY comment_access ON qs_comments TO qs_runtime USING (
    (org_id,ticket_id) IN (SELECT org_id,ticket_id FROM qs_tickets))
    WITH CHECK (author=qs_private.uid() AND (org_id,ticket_id) IN (SELECT org_id,ticket_id FROM qs_tickets));
-- Incident tables have no runtime grants until the incident workflow is implemented.
