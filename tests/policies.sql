-- Run with an administrative connection in a disposable PostgreSQL database.
BEGIN;
INSERT INTO public.qs_accounts (account_id, auth_user_id) VALUES
 ('qa-left', '6a734351-4e0e-4484-99c4-209375407b01'),
 ('qa-right', '6a734351-4e0e-4484-99c4-209375407b02');
INSERT INTO public.qs_transactions VALUES
 ('qa-left','qa-tx',NULL,'test','REF','2026-06-01','payment',100,'QA','failed'),
 ('qa-right','qa-tx',NULL,'test','REF','2026-06-01','payment',100,'QA','failed');
SET LOCAL ROLE qs_runtime;
DO $$
BEGIN
    IF EXISTS (SELECT account_id FROM public.qs_accounts) THEN
        RAISE EXCEPTION 'Unbound identity can read accounts';
    END IF;
    PERFORM set_config('qs.user_id','6a734351-4e0e-4484-99c4-209375407b01',true);
    IF (SELECT count(*) FROM public.qs_transactions) <> 1
       OR NOT EXISTS (SELECT FROM public.qs_transactions WHERE account_id='qa-left') THEN
        RAISE EXCEPTION 'Transaction visibility incorrect';
    END IF;
    INSERT INTO public.qs_investigations VALUES ('qa-test','qa-left','T1','2026-06-01','{}');
    IF (SELECT count(*) FROM public.qs_investigations) <> 1 THEN
        RAISE EXCEPTION 'History visibility incorrect';
    END IF;
    BEGIN
        INSERT INTO public.qs_investigations VALUES ('qa-bad','qa-right','T1','2026-06-01','{}');
        RAISE EXCEPTION 'Cross-account insert succeeded';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
        UPDATE public.qs_transactions SET status = 'success' WHERE account_id='qa-left';
        RAISE EXCEPTION 'Runtime can update source records';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    PERFORM set_config('qs.user_id','6a734351-4e0e-4484-99c4-209375407b02',true);
    IF EXISTS (SELECT FROM public.qs_investigations) THEN
        RAISE EXCEPTION 'Cross-account history visible';
    END IF;
END $$;
ROLLBACK;
