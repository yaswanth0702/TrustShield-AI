-- Async input is encrypted and temporary. Existing synchronous rows are unchanged.
CREATE TABLE app_v1.async_jobs (
 scan_id UUID PRIMARY KEY REFERENCES app_v1.scans(id) ON DELETE CASCADE,
 ciphertext BYTEA,
 priority SMALLINT NOT NULL CHECK(priority BETWEEN 0 AND 10),
 ready BOOLEAN NOT NULL DEFAULT false,
 attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 3),
 available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 lease_token UUID,
 lease_until TIMESTAMPTZ,
 error_code VARCHAR(64),
 CHECK ((lease_token IS NULL) = (lease_until IS NULL))
);
CREATE INDEX async_ready_idx ON app_v1.async_jobs(available_at,scan_id) WHERE ready AND ciphertext IS NOT NULL;
ALTER TABLE app_v1.outbox_events ADD COLUMN next_publish_at TIMESTAMPTZ NOT NULL DEFAULT now();
CREATE INDEX async_outbox_retry_idx ON app_v1.outbox_events(next_publish_at,id) WHERE published_at IS NULL;
