DO $$
DECLARE t text; client text;
BEGIN
    FOREACH t IN ARRAY ARRAY['qs_payment_imports','qs_imported_payments'] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC',t);
        FOREACH client IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
            IF EXISTS (SELECT FROM pg_roles WHERE rolname=client) THEN
                EXECUTE format('REVOKE ALL ON public.%I FROM %I',t,client);
            END IF;
        END LOOP;
    END LOOP;
END $$;
GRANT SELECT, INSERT ON qs_payment_imports, qs_imported_payments TO qs_runtime;
CREATE POLICY import_history ON qs_payment_imports FOR SELECT TO qs_runtime USING (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
);
CREATE POLICY import_create ON qs_payment_imports FOR INSERT TO qs_runtime WITH CHECK (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
    AND created_by=qs_private.uid()
    AND (org_id,customer_id) IN (SELECT org_id,customer_id FROM qs_customers WHERE account_id IS NULL)
    AND NOT EXISTS (SELECT FROM qs_simulated_payments s
        WHERE s.org_id=qs_payment_imports.org_id AND s.customer_id=qs_payment_imports.customer_id)
);
CREATE POLICY imported_read ON qs_imported_payments FOR SELECT TO qs_runtime USING (
    org_id=current_setting('qs.org_id',true) AND (
        qs_private.member_role(org_id) IN ('owner','manager') OR
        (org_id,customer_id) IN (SELECT org_id,customer_id FROM qs_customers WHERE account_id IS NULL)
    )
);
CREATE POLICY imported_create ON qs_imported_payments FOR INSERT TO qs_runtime WITH CHECK (
    org_id=current_setting('qs.org_id',true) AND qs_private.member_role(org_id) IN ('owner','manager')
    AND (org_id,customer_id,import_id) IN
        (SELECT org_id,customer_id,import_id FROM qs_payment_imports WHERE created_by=qs_private.uid())
    AND (org_id,customer_id) IN (SELECT org_id,customer_id FROM qs_customers WHERE account_id IS NULL)
);
