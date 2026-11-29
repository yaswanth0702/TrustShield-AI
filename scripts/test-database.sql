-- Run only on local preview; fixtures are rolled back.
BEGIN;
DO $$
DECLARE
    u UUID := gen_random_uuid();
    other_user UUID := gen_random_uuid();
    s UUID := gen_random_uuid();
    a UUID := gen_random_uuid();
    absent UUID := gen_random_uuid();
    affected integer;
BEGIN
    IF (SELECT count(*) FROM public.flyway_schema_history WHERE success AND version IN ('1','2','3','4','5','6','7','8','9','10')) <> 10 THEN
        RAISE EXCEPTION 'Expected ten successful migrations';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.scans legacy
        WHERE legacy.evidence::jsonb IS DISTINCT FROM
            COALESCE((SELECT jsonb_agg(e.detail ORDER BY e.position) FROM public.scan_evidence e WHERE e.scan_id=legacy.id), '[]'::jsonb)
    ) THEN
        RAISE EXCEPTION 'Legacy evidence backfill or atomic write mismatch';
    END IF;

    INSERT INTO app_v1.users(id,email_normalized,idp_subject)
    VALUES (u,u::text || '@example.invalid','test:' || u::text),
           (other_user,other_user::text || '@example.invalid','test:' || other_user::text);
    INSERT INTO app_v1.scans(id,owner_id,kind,state,idempotency_key,request_hmac,deadline_at)
    VALUES (s,u,'TEXT','QUEUED','test-key-123456789',repeat('a',64),now()+interval '1 hour');
    BEGIN
        INSERT INTO app_v1.scans(id,owner_id,kind,state,idempotency_key,request_hmac,deadline_at)
        VALUES (gen_random_uuid(),u,'TEXT','QUEUED','test-key-123456789',repeat('b',64),now()+interval '1 hour');
        RAISE EXCEPTION 'Duplicate owner key accepted';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;
    INSERT INTO app_v1.scans(id,owner_id,kind,state,idempotency_key,request_hmac,deadline_at)
    VALUES (gen_random_uuid(),other_user,'TEXT','QUEUED','test-key-123456789',repeat('a',64),now()+interval '1 hour');
    BEGIN
        INSERT INTO app_v1.scans(id,owner_id,kind,state,idempotency_key,request_hmac,deadline_at)
        VALUES (gen_random_uuid(),absent,'TEXT','QUEUED','test-key-987654321',repeat('a',64),now()+interval '1 hour');
        RAISE EXCEPTION 'Missing owner accepted';
    EXCEPTION WHEN foreign_key_violation THEN NULL;
    END;
    UPDATE app_v1.scans SET state='RUNNING',version=version+1 WHERE id=s AND owner_id=u AND version=0 AND state='QUEUED';
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 1 THEN RAISE EXCEPTION 'First optimistic update failed'; END IF;
    UPDATE app_v1.scans SET state='CANCELLED',version=version+1 WHERE id=s AND owner_id=u AND version=0;
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 0 THEN RAISE EXCEPTION 'Stale version accepted'; END IF;
    UPDATE app_v1.scans SET state='CANCELLED',version=version+1 WHERE id=s AND owner_id=other_user AND version=1;
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> 0 THEN RAISE EXCEPTION 'Wrong owner accepted'; END IF;
    BEGIN
        INSERT INTO app_v1.assessments(id,scan_id,policy_version,status,score,score_kind)
        VALUES (a,s,'test','INCONCLUSIVE',0,'NONE');
        RAISE EXCEPTION 'Inconclusive score accepted';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO app_v1.assessments(id,scan_id,policy_version,status,score,score_kind)
        VALUES (a,s,'test','AVAILABLE',70,'HEURISTIC');
        INSERT INTO app_v1.evidence(id,assessment_id,position,code,source,source_version,detail)
        VALUES (gen_random_uuid(),a,-1,'test','test','1','test');
        RAISE EXCEPTION 'Invalid evidence accepted';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    IF EXISTS (SELECT 1 FROM app_v1.assessments WHERE id=a) THEN
        RAISE EXCEPTION 'Atomic rollback failed';
    END IF;
    BEGIN
        INSERT INTO public.scan_evidence(scan_id,position,detail) VALUES (absent,0,'test');
        RAISE EXCEPTION 'Orphan preview evidence accepted';
    EXCEPTION WHEN foreign_key_violation THEN NULL;
    END;
END $$;
ROLLBACK;
SELECT 'PASS: Flyway, evidence backfill, foreign keys, scoped uniqueness, optimistic locking, checks and rollback' AS result;
