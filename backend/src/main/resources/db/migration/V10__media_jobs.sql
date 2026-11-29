CREATE TABLE app_v1.media_admission (id INTEGER PRIMARY KEY CHECK(id=1));
INSERT INTO app_v1.media_admission VALUES(1);
CREATE TABLE app_v1.media_jobs (
 id UUID PRIMARY KEY,
 owner_id UUID NOT NULL REFERENCES app_v1.users(id),
 request_key UUID NOT NULL,
 request_hmac CHAR(64) NOT NULL,
 state VARCHAR(16) NOT NULL DEFAULT 'QUEUED' CHECK(state IN ('QUEUED','RUNNING','COMPLETED','FAILED','EXPIRED')),
 ciphertext BYTEA,
 report JSONB,
 error_code VARCHAR(64),
 ready BOOLEAN NOT NULL DEFAULT false,
 attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 3),
 next_publish TIMESTAMPTZ NOT NULL DEFAULT now(),
 available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 lease UUID,
 lease_until TIMESTAMPTZ,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 deadline TIMESTAMPTZ NOT NULL DEFAULT now()+interval '15 minutes',
 retention_until TIMESTAMPTZ NOT NULL DEFAULT now()+interval '24 hours',
 UNIQUE(owner_id,request_key),
 CHECK ((state IN ('QUEUED','RUNNING')) = (ciphertext IS NOT NULL)),
 CHECK (ciphertext IS NULL OR octet_length(ciphertext) BETWEEN 29 AND 8388636),
 CHECK ((state='RUNNING') = (lease IS NOT NULL AND lease_until IS NOT NULL)),
 CHECK ((state='COMPLETED') = (report IS NOT NULL))
);
CREATE INDEX media_owner_idx ON app_v1.media_jobs(owner_id,created_at DESC);
CREATE INDEX media_publish_idx ON app_v1.media_jobs(next_publish) WHERE state='QUEUED' AND NOT ready;
CREATE INDEX media_claim_idx ON app_v1.media_jobs(available_at,created_at) WHERE state='QUEUED' AND ready;
CREATE INDEX media_retention_idx ON app_v1.media_jobs(retention_until);
