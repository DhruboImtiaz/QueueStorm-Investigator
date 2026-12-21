DO $$
DECLARE t text; client text;
BEGIN
    FOREACH t IN ARRAY ARRAY['qs_reconciliations','qs_reconciliation_reviews'] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC',t);
        FOREACH client IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
            IF EXISTS (SELECT FROM pg_roles WHERE rolname=client) THEN
                EXECUTE format('REVOKE ALL ON public.%I FROM %I',t,client);
            END IF;
        END LOOP;
    END LOOP;
END $$;
GRANT SELECT, INSERT ON qs_reconciliations, qs_reconciliation_reviews TO qs_runtime;
GRANT UPDATE(status,inputs,report) ON qs_reconciliations TO qs_runtime;
CREATE POLICY runs_read ON qs_reconciliations FOR SELECT TO qs_runtime USING (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
);
CREATE POLICY runs_create ON qs_reconciliations FOR INSERT TO qs_runtime WITH CHECK (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
    AND created_by=qs_private.uid() AND status='queued'
);
CREATE POLICY runs_finish ON qs_reconciliations FOR UPDATE TO qs_runtime USING (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
    AND created_by=qs_private.uid() AND status='queued'
) WITH CHECK (status IN ('complete','failed') AND created_by=qs_private.uid());
CREATE POLICY reviews_read ON qs_reconciliation_reviews FOR SELECT TO qs_runtime USING (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
);
CREATE POLICY reviews_create ON qs_reconciliation_reviews FOR INSERT TO qs_runtime WITH CHECK (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
    AND reviewed_by=qs_private.uid() AND (org_id,run_id) IN
      (SELECT org_id,run_id FROM qs_reconciliations WHERE status='complete')
);
