-- Keep the original JSON evidence for historical compatibility; normalized evidence is used for reads.
CREATE TABLE public.scan_evidence (
    scan_id UUID NOT NULL REFERENCES public.scans(id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    detail TEXT NOT NULL CHECK (length(trim(detail)) BETWEEN 1 AND 1000),
    PRIMARY KEY (scan_id, position)
);
INSERT INTO public.scan_evidence(scan_id, position, detail)
SELECT s.id, (e.ordinality - 1)::integer, e.detail
FROM public.scans s
CROSS JOIN LATERAL jsonb_array_elements_text(s.evidence::jsonb)
    WITH ORDINALITY AS e(detail, ordinality);

ALTER TABLE public.scans ADD COLUMN idempotency_key VARCHAR(128);
ALTER TABLE public.scans ADD COLUMN request_hmac CHAR(64);
ALTER TABLE public.scans ADD CONSTRAINT preview_idempotency_pair CHECK (
    (idempotency_key IS NULL AND request_hmac IS NULL) OR
    (idempotency_key IS NOT NULL AND request_hmac IS NOT NULL
      AND idempotency_key ~ '^[A-Za-z0-9._:-]{16,128}$'
      AND request_hmac ~ '^[0-9a-f]{64}$')
);
ALTER TABLE public.scans ADD CONSTRAINT preview_idempotency_unique UNIQUE (idempotency_key);
