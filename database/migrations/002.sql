-- Runtime has no password until provisioned separately by an administrator.
CREATE ROLE qs_runtime LOGIN NOINHERIT;
ALTER TABLE public.qs_accounts ADD COLUMN auth_user_id uuid UNIQUE;
ALTER TABLE public.qs_accounts ALTER COLUMN token_hash DROP NOT NULL;
ALTER TABLE public.qs_accounts ADD CONSTRAINT qs_one_identity
    CHECK ((token_hash IS NULL) <> (auth_user_id IS NULL));

CREATE INDEX qs_order_lookup ON public.qs_transactions(account_id, order_id);
GRANT USAGE ON SCHEMA public TO qs_runtime;
REVOKE ALL ON public.qs_accounts, public.qs_orders, public.qs_transactions,
    public.qs_investigations FROM PUBLIC;

DO $$
DECLARE
    client_role text;
BEGIN
    FOREACH client_role IN ARRAY ARRAY['anon', 'authenticated', 'service_role'] LOOP
        IF EXISTS (SELECT FROM pg_roles WHERE rolname = client_role) THEN
            EXECUTE format('REVOKE ALL ON public.qs_accounts, public.qs_orders,
                public.qs_transactions, public.qs_investigations FROM %I', client_role);
        END IF;
    END LOOP;
END $$;

GRANT SELECT (account_id, auth_user_id) ON public.qs_accounts TO qs_runtime;
GRANT SELECT ON public.qs_transactions TO qs_runtime;
GRANT SELECT, INSERT ON public.qs_investigations TO qs_runtime;

-- Unset or cleared transaction-local identity must resolve to no rows.
CREATE POLICY qs_identity ON public.qs_accounts FOR SELECT TO qs_runtime
    USING (auth_user_id = (SELECT NULLIF(current_setting('qs.user_id', true), '')::uuid));
CREATE POLICY qs_read_transactions ON public.qs_transactions FOR SELECT TO qs_runtime
    USING (account_id IN (SELECT account_id FROM public.qs_accounts));
CREATE POLICY qs_read_history ON public.qs_investigations FOR SELECT TO qs_runtime
    USING (account_id IN (SELECT account_id FROM public.qs_accounts));
CREATE POLICY qs_append_history ON public.qs_investigations FOR INSERT TO qs_runtime
    WITH CHECK (account_id IN (SELECT account_id FROM public.qs_accounts));
-- Orders are never queried directly by the API. RLS intentionally denies all runtime access.
