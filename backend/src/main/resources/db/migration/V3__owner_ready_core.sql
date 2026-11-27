-- Separate namespace: anonymous preview scans are never assigned to an account.
CREATE SCHEMA app_v1;
CREATE TABLE app_v1.users (
    id UUID PRIMARY KEY,
    email_normalized VARCHAR(320) NOT NULL UNIQUE CHECK (email_normalized = lower(trim(email_normalized)) AND length(email_normalized) > 0),
    password_hash TEXT,
    idp_subject TEXT UNIQUE,
    role VARCHAR(16) NOT NULL DEFAULT 'USER' CHECK (role IN ('USER','ANALYST','ADMIN')),
    status VARCHAR(16) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','DISABLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((password_hash IS NOT NULL) <> (idp_subject IS NOT NULL))
);
CREATE TABLE app_v1.sessions (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES app_v1.users(id) ON DELETE CASCADE,
    refresh_token_hash CHAR(64) NOT NULL UNIQUE CHECK (refresh_token_hash ~ '^[0-9a-f]{64}$'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    CHECK (expires_at > created_at),
    CHECK (revoked_at IS NULL OR revoked_at >= created_at)
);
CREATE INDEX sessions_user_idx ON app_v1.sessions(user_id);
CREATE TABLE app_v1.scans (
    id UUID PRIMARY KEY,
    owner_id UUID NOT NULL REFERENCES app_v1.users(id),
    kind VARCHAR(16) NOT NULL CHECK (kind IN ('TEXT','URL','SMS','EMAIL','JOB','RENTAL','DOCUMENT','AUDIO','VIDEO')),
    state VARCHAR(16) NOT NULL CHECK (state IN ('QUEUED','RUNNING','COMPLETED','FAILED','CANCELLED','EXPIRED')),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    idempotency_key VARCHAR(128) NOT NULL CHECK (idempotency_key ~ '^[A-Za-z0-9._:-]{16,128}$'),
    request_hmac CHAR(64) NOT NULL CHECK (request_hmac ~ '^[0-9a-f]{64}$'),
    deadline_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ,
    UNIQUE (owner_id, idempotency_key),
    CHECK (deadline_at > created_at),
    CHECK (updated_at >= created_at),
    CHECK (deleted_at IS NULL OR deleted_at >= created_at)
);
CREATE INDEX v1_scans_owner_history_idx ON app_v1.scans(owner_id, created_at DESC, id DESC) WHERE deleted_at IS NULL;
CREATE INDEX v1_scans_recovery_idx ON app_v1.scans(state, deadline_at) WHERE deleted_at IS NULL AND state IN ('QUEUED','RUNNING');

CREATE TABLE app_v1.scan_inputs (
    id UUID PRIMARY KEY,
    scan_id UUID NOT NULL REFERENCES app_v1.scans(id) ON DELETE CASCADE,
    object_key TEXT NOT NULL UNIQUE,
    content_type VARCHAR(128) NOT NULL,
    byte_size BIGINT NOT NULL CHECK (byte_size > 0),
    expires_at TIMESTAMPTZ NOT NULL,
    deleted_at TIMESTAMPTZ
);
CREATE INDEX v1_inputs_scan_idx ON app_v1.scan_inputs(scan_id);
CREATE INDEX v1_inputs_expiry_idx ON app_v1.scan_inputs(expires_at) WHERE deleted_at IS NULL;

CREATE TABLE app_v1.detector_attempts (
    id UUID PRIMARY KEY,
    scan_id UUID NOT NULL REFERENCES app_v1.scans(id) ON DELETE CASCADE,
    detector VARCHAR(64) NOT NULL,
    detector_version VARCHAR(64) NOT NULL,
    attempt_no INTEGER NOT NULL CHECK (attempt_no > 0),
    lease_token UUID NOT NULL UNIQUE,
    lease_expires_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(16) NOT NULL CHECK (status IN ('RUNNING','SUCCEEDED','FAILED','EXPIRED','CANCELLED')),
    error_code VARCHAR(64),
    UNIQUE (scan_id, detector, detector_version, attempt_no)
);
CREATE INDEX v1_attempt_recovery_idx ON app_v1.detector_attempts(lease_expires_at) WHERE status = 'RUNNING';

CREATE TABLE app_v1.assessments (
    id UUID PRIMARY KEY,
    scan_id UUID NOT NULL REFERENCES app_v1.scans(id) ON DELETE CASCADE,
    policy_version VARCHAR(64) NOT NULL,
    status VARCHAR(16) NOT NULL CHECK (status IN ('AVAILABLE','PARTIAL','INCONCLUSIVE','UNAVAILABLE')),
    score SMALLINT CHECK (score BETWEEN 0 AND 100),
    score_kind VARCHAR(32) NOT NULL CHECK (score_kind IN ('HEURISTIC','SPAM_MODEL_UNCALIBRATED','NONE')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (scan_id, policy_version),
    CHECK ((status IN ('INCONCLUSIVE','UNAVAILABLE') AND score IS NULL AND score_kind = 'NONE')
        OR (status = 'AVAILABLE' AND score IS NOT NULL AND score_kind <> 'NONE')
        OR (status = 'PARTIAL' AND ((score IS NULL AND score_kind = 'NONE') OR (score IS NOT NULL AND score_kind <> 'NONE'))))
);
CREATE TABLE app_v1.evidence (
    id UUID PRIMARY KEY,
    assessment_id UUID NOT NULL REFERENCES app_v1.assessments(id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    code VARCHAR(64) NOT NULL,
    source VARCHAR(64) NOT NULL,
    source_version VARCHAR(64) NOT NULL,
    observed_at TIMESTAMPTZ,
    detail VARCHAR(1000) NOT NULL,
    UNIQUE (assessment_id, position)
);
CREATE TABLE app_v1.outbox_events (
    id UUID PRIMARY KEY,
    scan_id UUID NOT NULL REFERENCES app_v1.scans(id) ON DELETE CASCADE,
    event_type VARCHAR(64) NOT NULL,
    schema_version INTEGER NOT NULL DEFAULT 1 CHECK (schema_version > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0)
);
CREATE INDEX v1_outbox_pending_idx ON app_v1.outbox_events(created_at, id) WHERE published_at IS NULL;
CREATE INDEX v1_outbox_scan_idx ON app_v1.outbox_events(scan_id);
CREATE TABLE app_v1.processed_events (
    consumer_id VARCHAR(64) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_id, event_id)
);
