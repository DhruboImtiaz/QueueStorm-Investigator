BEGIN;
SET LOCAL ROLE qs_runtime;
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000001',true);
INSERT INTO qs_profiles VALUES (qs_private.uid(),'First owner') ON CONFLICT(user_id) DO NOTHING;
INSERT INTO qs_organizations VALUES ('red','Red',qs_private.uid(),1);
INSERT INTO qs_memberships VALUES ('red',qs_private.uid(),'owner');
INSERT INTO qs_customers (org_id,customer_id,name) VALUES ('red','buyer','Customer');
INSERT INTO qs_tickets (org_id,ticket_id,customer_id,complaint,status,created_at)
 VALUES ('red','ticket','buyer','Payment failed','open',1),('red','unassigned','buyer','Refund','open',2);
-- Only the migration administrator can attach a verified payment account.
RESET ROLE;
INSERT INTO qs_accounts (account_id,token_hash) VALUES ('qa-source','qa-test-hash');
INSERT INTO qs_transactions VALUES
 ('qa-source','qa-tx',NULL,'test','REF','2026-06-01','payment',100,'QA','failed');
UPDATE qs_customers SET account_id='qa-source' WHERE org_id='red' AND customer_id='buyer';
SET LOCAL ROLE qs_runtime;
SELECT set_config('qs.org_id','red',true);
INSERT INTO qs_customers (org_id,customer_id,name) VALUES ('red','demo','Demo');
INSERT INTO qs_tickets (org_id,ticket_id,customer_id,complaint,status,created_at)
 VALUES ('red','simulation','demo','Demo failed','open',3);
INSERT INTO qs_simulated_payments VALUES
 ('red','demo','TX','O','G','P','2026-10-15','payment',150,'BDT','Shop','failed','none','none');
INSERT INTO qs_simulation_labels VALUES ('red','simulation','demo','TX','failed',qs_private.uid());
DO $$
BEGIN
 IF (SELECT count(*) FROM qs_simulated_payments)<>1 OR (SELECT count(*) FROM qs_simulation_labels)<>1 THEN
   RAISE EXCEPTION 'Owner missing simulation';
 END IF;
END $$;
INSERT INTO qs_customers (org_id,customer_id,name) VALUES ('red','csv','Imported customer');
INSERT INTO qs_tickets (org_id,ticket_id,customer_id,complaint,status,created_at)
 VALUES ('red','csv-ticket','csv','Payment failed','open',4);
INSERT INTO qs_payment_imports VALUES ('red','batch','csv',qs_private.uid(),4,'sample.csv',1,0);
INSERT INTO qs_imported_payments VALUES
 ('red','csv','batch','TX-2','O','demo','P2','2026-10-15','payment',150,'BDT','Shop','failed',NULL,NULL);
DO $$
BEGIN
 IF (SELECT count(*) FROM qs_payment_imports)<>1 OR (SELECT count(*) FROM qs_imported_payments)<>1 THEN
    RAISE EXCEPTION 'Owner missing CSV payments';
 END IF;
 BEGIN
    INSERT INTO qs_payment_imports VALUES ('red','bad','demo',qs_private.uid(),5,'bad.csv',1,0);
    RAISE EXCEPTION 'Import into simulator customer allowed';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
 BEGIN
    INSERT INTO qs_payment_imports VALUES ('red','bad','buyer',qs_private.uid(),5,'bad.csv',1,0);
    RAISE EXCEPTION 'Import into account customer allowed';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
INSERT INTO qs_invitations VALUES ('claim','red','a@example.test','agent','hash',4102444800,NULL);
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000002',true);
INSERT INTO qs_profiles VALUES (qs_private.uid(),'Second owner');
INSERT INTO qs_organizations VALUES ('blue','Blue',qs_private.uid(),2);
INSERT INTO qs_memberships VALUES ('blue',qs_private.uid(),'owner');
DO $$
BEGIN
 IF EXISTS (SELECT FROM qs_organizations WHERE org_id='red') OR EXISTS (SELECT FROM qs_tickets)
    OR EXISTS (SELECT FROM qs_simulated_payments) OR EXISTS (SELECT FROM qs_simulation_labels)
    OR EXISTS (SELECT FROM qs_imported_payments) OR EXISTS (SELECT FROM qs_payment_imports)
    OR EXISTS (SELECT FROM qs_invitations) OR EXISTS (SELECT FROM qs_transactions)
    OR (SELECT count(*) FROM qs_memberships) <> 1 THEN
     RAISE EXCEPTION 'Organizations are not isolated';
 END IF;
 BEGIN
    INSERT INTO qs_memberships VALUES ('red',qs_private.uid(),'owner');
    RAISE EXCEPTION 'Owner escalation';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
 BEGIN
    INSERT INTO qs_comments VALUES ('red','ticket','id',qs_private.uid(),'denied',1);
    RAISE EXCEPTION 'Cross-tenant comment';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000003',true);
SELECT set_config('qs.email','a@example.test',true);
SELECT set_config('qs.invite','hash',true);
INSERT INTO qs_profiles VALUES (qs_private.uid(),'Agent');
INSERT INTO qs_memberships (org_id,user_id,role)
 SELECT org_id,qs_private.uid(),role FROM qs_invitations
 WHERE token_hash='hash' AND email='a@example.test' AND accepted_by IS NULL;
UPDATE qs_invitations SET accepted_by=qs_private.uid() WHERE token_hash='hash' RETURNING org_id,role;
DO $$
BEGIN
 IF EXISTS (SELECT FROM qs_transactions) OR EXISTS (SELECT FROM qs_simulated_payments)
    OR EXISTS (SELECT FROM qs_simulation_labels) OR EXISTS (SELECT FROM qs_imported_payments) THEN
    RAISE EXCEPTION 'Unassigned agent can read customer payments';
 END IF;
END $$;
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000001',true);
UPDATE qs_tickets SET status='assigned',assignee='00000000-0000-4000-a000-000000000003'
 WHERE org_id='red' AND ticket_id IN ('ticket','simulation','csv-ticket');
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000003',true);
DO $$
BEGIN
 IF (SELECT count(*) FROM qs_simulated_payments)<>1 OR EXISTS (SELECT FROM qs_simulation_labels) THEN
    RAISE EXCEPTION 'Agent must see assigned payments without answers';
 END IF;
 BEGIN
    INSERT INTO qs_simulated_payments VALUES
      ('red','demo','BAD','O','G','P2','2026-10-15','payment',150,'BDT','Shop','failed','none','none');
    RAISE EXCEPTION 'Agent wrote payments';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
 IF (SELECT count(*) FROM qs_imported_payments)<>1 OR EXISTS (SELECT FROM qs_payment_imports) THEN
    RAISE EXCEPTION 'Agent must see assigned CSV payments without import history';
 END IF;
 BEGIN
    INSERT INTO qs_payment_imports VALUES ('red','bad','csv',qs_private.uid(),5,'bad.csv',1,0);
    RAISE EXCEPTION 'Agent created import';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
 IF (SELECT count(*) FROM qs_tickets) <> 3 OR (SELECT count(*) FROM qs_profiles) <> 2 THEN
    RAISE EXCEPTION 'Agent access incorrect';
 END IF;
 IF NOT EXISTS (SELECT FROM qs_transactions WHERE account_id='qa-source') THEN
    RAISE EXCEPTION 'Assigned agent missing customer evidence';
 END IF;
 PERFORM set_config('qs.org_id','blue',true);
 IF EXISTS (SELECT FROM qs_transactions) OR EXISTS (SELECT FROM qs_simulated_payments)
    OR EXISTS (SELECT FROM qs_imported_payments) THEN
    RAISE EXCEPTION 'Payment evidence visible outside active workspace';
 END IF;
 PERFORM set_config('qs.org_id','red',true);
 BEGIN
    UPDATE qs_tickets SET status='resolved',resolution='bypass' WHERE ticket_id='ticket';
    RAISE EXCEPTION 'Self-approval';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
INSERT INTO qs_comments VALUES ('red','ticket','note',qs_private.uid(),'Agent note',1);
INSERT INTO qs_ticket_investigations VALUES ('red','ticket','i',qs_private.uid(),'{}',1);
INSERT INTO qs_evidence VALUES ('red','ticket','i','no_match');
UPDATE qs_tickets SET status='review',resolution='Investigated' WHERE ticket_id='ticket' RETURNING status;
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000001',true);
UPDATE qs_tickets SET status='resolved',assignee=NULL WHERE org_id='red' AND ticket_id='ticket';
UPDATE qs_tickets SET status='open',assignee=NULL WHERE org_id='red' AND ticket_id IN ('simulation','csv-ticket');
DELETE FROM qs_memberships WHERE org_id='red' AND user_id='00000000-0000-4000-a000-000000000003';
DO $$
BEGIN
 IF NOT EXISTS (
    SELECT FROM qs_comments c
    LEFT JOIN qs_memberships m ON m.org_id=c.org_id AND m.user_id=c.author
    LEFT JOIN qs_profiles p ON p.user_id=m.user_id
    WHERE c.org_id='red' AND c.body='Agent note' AND p.display_name IS NULL
 ) THEN RAISE EXCEPTION 'Former member note visibility incorrect'; END IF;
END $$;
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000003',true);
DO $$
BEGIN
 IF EXISTS (SELECT FROM qs_tickets) OR EXISTS (SELECT FROM qs_comments)
    OR EXISTS (SELECT FROM qs_transactions)
    OR EXISTS (SELECT FROM qs_simulated_payments) OR EXISTS (SELECT FROM qs_simulation_labels)
    OR EXISTS (SELECT FROM qs_imported_payments) OR EXISTS (SELECT FROM qs_payment_imports)
    OR EXISTS (SELECT FROM qs_ticket_investigations) OR EXISTS (SELECT FROM qs_evidence) THEN
     RAISE EXCEPTION 'Removed member retained access';
 END IF;
 BEGIN
    INSERT INTO qs_memberships VALUES ('red',qs_private.uid(),'agent');
    RAISE EXCEPTION 'Used invitation restored removed membership';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
ROLLBACK;
