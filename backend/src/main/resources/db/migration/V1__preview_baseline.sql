-- Adopt the pre-Flyway local preview without deleting its anonymous records.
CREATE TABLE IF NOT EXISTS public.scans (
    id UUID PRIMARY KEY,
    kind VARCHAR(8) NOT NULL,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    level VARCHAR(32) NOT NULL,
    evidence TEXT NOT NULL,
    method VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS scans_created_at_idx ON public.scans(created_at);

-- Fail transactionally on unexpected legacy data rather than silently discard it.
ALTER TABLE public.scans
    ADD CONSTRAINT preview_scan_kind_check CHECK (kind IN ('TEXT','URL','SMS')),
    ADD CONSTRAINT preview_scan_level_check CHECK (level IN
        ('HIGH','REVIEW','LIMITED_SIGNALS','SPAM_SIGNALS','LIMITED_SPAM_SIGNALS','INCONCLUSIVE')),
    ADD CONSTRAINT preview_evidence_array_check CHECK (jsonb_typeof(evidence::jsonb) = 'array'),
    ADD CONSTRAINT preview_method_check CHECK (length(trim(method)) > 0);
