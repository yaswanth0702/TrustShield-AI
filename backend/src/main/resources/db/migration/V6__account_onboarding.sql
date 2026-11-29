ALTER TABLE app_v1.users ADD COLUMN full_name VARCHAR(100);
ALTER TABLE app_v1.users ADD COLUMN accepted_terms_version VARCHAR(32);
ALTER TABLE app_v1.users ADD COLUMN accepted_terms_at TIMESTAMPTZ;
ALTER TABLE app_v1.users ADD COLUMN email_verified_at TIMESTAMPTZ;
ALTER TABLE app_v1.users ADD CONSTRAINT user_terms_pair CHECK ((accepted_terms_version IS NULL)=(accepted_terms_at IS NULL));
CREATE TABLE app_v1.account_codes (
 user_id UUID NOT NULL REFERENCES app_v1.users(id) ON DELETE CASCADE,
 purpose VARCHAR(12) NOT NULL CHECK (purpose IN ('VERIFY','RESET')),
 code_hash CHAR(64) NOT NULL,
 expires_at TIMESTAMPTZ NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
 issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(user_id,purpose)
);
