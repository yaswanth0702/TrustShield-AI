CREATE TABLE app_v1.used_refresh_tokens (
    token_hash CHAR(64) PRIMARY KEY CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    session_id UUID NOT NULL REFERENCES app_v1.sessions(id) ON DELETE CASCADE,
    used_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX used_refresh_session_idx ON app_v1.used_refresh_tokens(session_id);
CREATE INDEX sessions_expiry_idx ON app_v1.sessions(expires_at);
ALTER TABLE app_v1.assessments ADD COLUMN level VARCHAR(32);
ALTER TABLE app_v1.assessments ADD COLUMN method VARCHAR(40);
ALTER TABLE app_v1.assessments ADD CONSTRAINT assessment_preview_metadata_check
    CHECK ((level IS NULL AND method IS NULL) OR
        (level IS NOT NULL AND method IS NOT NULL AND length(trim(method)) > 0
         AND level IN ('HIGH','REVIEW','LIMITED_SIGNALS','SPAM_SIGNALS','LIMITED_SPAM_SIGNALS','INCONCLUSIVE')));
