DO $$
DECLARE t text; client text;
BEGIN
    FOREACH t IN ARRAY ARRAY['qs_simulated_payments','qs_simulation_labels'] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC',t);
        FOREACH client IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
            IF EXISTS (SELECT FROM pg_roles WHERE rolname=client) THEN
                EXECUTE format('REVOKE ALL ON public.%I FROM %I',t,client);
            END IF;
        END LOOP;
    END LOOP;
END $$;
GRANT SELECT, INSERT ON qs_simulated_payments, qs_simulation_labels TO qs_runtime;
-- Customer visibility already requires membership and, for agents, an assigned ticket.
CREATE POLICY simulation_read ON qs_simulated_payments FOR SELECT TO qs_runtime USING (
    org_id=current_setting('qs.org_id',true) AND
    (org_id,customer_id) IN (SELECT org_id,customer_id FROM qs_customers WHERE account_id IS NULL)
);
CREATE POLICY simulation_create ON qs_simulated_payments FOR INSERT TO qs_runtime WITH CHECK (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager') AND
    (org_id,customer_id) IN (SELECT org_id,customer_id FROM qs_customers WHERE account_id IS NULL)
);
CREATE POLICY labels_read ON qs_simulation_labels FOR SELECT TO qs_runtime USING (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
);
CREATE POLICY labels_create ON qs_simulation_labels FOR INSERT TO qs_runtime WITH CHECK (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
    AND created_by=qs_private.uid() AND
    (org_id,ticket_id,customer_id) IN (SELECT org_id,ticket_id,customer_id FROM qs_tickets)
);
