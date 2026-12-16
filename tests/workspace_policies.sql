BEGIN;
SET LOCAL ROLE qs_runtime;
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000001',true);
INSERT INTO qs_profiles VALUES (qs_private.uid(),'First owner') ON CONFLICT(user_id) DO NOTHING;
INSERT INTO qs_organizations VALUES ('red','Red',qs_private.uid(),1);
INSERT INTO qs_memberships VALUES ('red',qs_private.uid(),'owner');
INSERT INTO qs_customers (org_id,customer_id,name) VALUES ('red','buyer','Customer');
INSERT INTO qs_tickets (org_id,ticket_id,customer_id,complaint,status,created_at)
 VALUES ('red','ticket','buyer','Payment failed','open',1),('red','unassigned','buyer','Refund','open',2);
INSERT INTO qs_invitations VALUES ('claim','red','a@example.test','agent','hash',4102444800,NULL);
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000002',true);
INSERT INTO qs_profiles VALUES (qs_private.uid(),'Second owner');
INSERT INTO qs_organizations VALUES ('blue','Blue',qs_private.uid(),2);
INSERT INTO qs_memberships VALUES ('blue',qs_private.uid(),'owner');
DO $$
BEGIN
 IF EXISTS (SELECT FROM qs_organizations WHERE org_id='red') OR EXISTS (SELECT FROM qs_tickets)
    OR EXISTS (SELECT FROM qs_invitations) OR (SELECT count(*) FROM qs_memberships) <> 1 THEN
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
UPDATE qs_invitations SET accepted_by=qs_private.uid() WHERE token_hash='hash' RETURNING org_id,role;
INSERT INTO qs_memberships VALUES ('red',qs_private.uid(),'agent');
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000001',true);
UPDATE qs_tickets SET status='assigned',assignee='00000000-0000-4000-a000-000000000003'
 WHERE org_id='red' AND ticket_id='ticket';
SELECT set_config('qs.user_id','00000000-0000-4000-a000-000000000003',true);
DO $$
BEGIN
 IF (SELECT count(*) FROM qs_tickets) <> 1 OR (SELECT count(*) FROM qs_profiles) <> 2 THEN
    RAISE EXCEPTION 'Agent access incorrect';
 END IF;
 BEGIN
    UPDATE qs_tickets SET status='resolved',resolution='bypass' WHERE ticket_id='ticket';
    RAISE EXCEPTION 'Self-approval';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
INSERT INTO qs_ticket_investigations VALUES ('red','ticket','i',qs_private.uid(),'{}',1);
INSERT INTO qs_evidence VALUES ('red','ticket','i','no_match');
UPDATE qs_tickets SET status='review',resolution='Investigated' WHERE ticket_id='ticket' RETURNING status;
ROLLBACK;
