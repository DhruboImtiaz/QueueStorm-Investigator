DO $$
DECLARE t text; client text;
BEGIN
    FOREACH t IN ARRAY ARRAY['qs_portal_access','qs_case_events','qs_case_files'] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC',t);
        FOREACH client IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
            IF EXISTS (SELECT FROM pg_roles WHERE rolname=client) THEN
                EXECUTE format('REVOKE ALL ON public.%I FROM %I',t,client);
            END IF;
        END LOOP;
    END LOOP;
END $$;

GRANT SELECT,INSERT,DELETE ON qs_portal_access TO qs_runtime;
GRANT SELECT,INSERT ON qs_case_events,qs_case_files TO qs_runtime;
GRANT UPDATE(stage,revision,reopened_at) ON qs_tickets TO qs_runtime;
CREATE POLICY portal_admin ON qs_portal_access TO qs_runtime
    USING (org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id)='owner');
CREATE POLICY portal_self ON qs_portal_access FOR SELECT TO qs_runtime
    USING (email=current_setting('qs.email',true) AND qs_private.uid() IS NOT NULL);
CREATE POLICY portal_name ON qs_organizations FOR SELECT TO qs_runtime USING (
    org_id IN (SELECT org_id FROM qs_portal_access WHERE email=current_setting('qs.email',true))
);

-- Only customer-originated tickets under the current grant are visible in portal mode.
CREATE POLICY portal_ticket ON qs_tickets FOR SELECT TO qs_runtime USING (
    requester=qs_private.uid() AND portal_id=current_setting('qs.portal_id',true)
    AND (org_id,customer_id,portal_id) IN
        (SELECT org_id,customer_id,access_id FROM qs_portal_access WHERE email=current_setting('qs.email',true))
);
CREATE POLICY portal_create ON qs_tickets FOR INSERT TO qs_runtime WITH CHECK (
    requester=qs_private.uid() AND portal_id=current_setting('qs.portal_id',true)
    AND status='open' AND stage IS NULL AND assignee IS NULL AND revision=0
    AND (org_id,customer_id,portal_id) IN
        (SELECT org_id,customer_id,access_id FROM qs_portal_access WHERE email=current_setting('qs.email',true))
);
CREATE POLICY portal_reply ON qs_tickets FOR UPDATE TO qs_runtime
    USING (requester=qs_private.uid() AND portal_id=current_setting('qs.portal_id',true)
           AND (stage='awaiting_customer' OR (status='resolved' AND stage IS NULL)))
    WITH CHECK (requester=qs_private.uid() AND portal_id=current_setting('qs.portal_id',true)
           AND ((status='open' AND stage='reopened') OR (status='assigned' AND stage IS NULL)));
CREATE POLICY agent_stage ON qs_tickets FOR UPDATE TO qs_runtime
    USING (qs_private.member_role(org_id)='agent' AND assignee=qs_private.uid() AND status='assigned')
    WITH CHECK (assignee=qs_private.uid() AND status='assigned');

CREATE POLICY case_events ON qs_case_events TO qs_runtime USING (
    org_id=current_setting('qs.org_id',true)
    AND (org_id,ticket_id) IN (SELECT org_id,ticket_id FROM qs_tickets)
    AND (nullif(current_setting('qs.portal_id',true),'') IS NULL OR action IN ('request','reply','customer_reopen'))
) WITH CHECK (
    org_id=current_setting('qs.org_id',true) AND actor=qs_private.uid()
    AND (org_id,ticket_id) IN (SELECT org_id,ticket_id FROM qs_tickets)
    AND (nullif(current_setting('qs.portal_id',true),'') IS NULL OR action IN ('created','reply','customer_reopen'))
);
CREATE POLICY case_files ON qs_case_files TO qs_runtime USING (
    org_id=current_setting('qs.org_id',true)
    AND (org_id,ticket_id) IN (SELECT org_id,ticket_id FROM qs_tickets)
    AND (nullif(current_setting('qs.portal_id',true),'') IS NULL OR (audience='customer' AND author=qs_private.uid()))
) WITH CHECK (
    org_id=current_setting('qs.org_id',true) AND author=qs_private.uid()
    AND (org_id,ticket_id) IN (SELECT org_id,ticket_id FROM qs_tickets)
    AND ((audience='internal') = (nullif(current_setting('qs.portal_id',true),'') IS NULL))
);
CREATE POLICY staff_comments ON qs_comments AS RESTRICTIVE TO qs_runtime
    USING (nullif(current_setting('qs.portal_id',true),'') IS NULL);
CREATE POLICY staff_analysis ON qs_ticket_investigations AS RESTRICTIVE FOR SELECT TO qs_runtime
    USING (nullif(current_setting('qs.portal_id',true),'') IS NULL);
CREATE POLICY staff_reasons ON qs_evidence AS RESTRICTIVE FOR SELECT TO qs_runtime
    USING (nullif(current_setting('qs.portal_id',true),'') IS NULL);
