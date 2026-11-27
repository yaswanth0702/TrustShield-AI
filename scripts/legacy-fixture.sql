-- Only for an isolated CI database; simulates the Phase 3 schema.
CREATE TABLE public.scans (
  id UUID PRIMARY KEY,
  kind VARCHAR(8) NOT NULL,
  score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
  level VARCHAR(32) NOT NULL,
  evidence TEXT NOT NULL,
  method VARCHAR(40) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX scans_created_at_idx ON public.scans(created_at);
INSERT INTO public.scans(id,kind,score,level,evidence,method,created_at)
VALUES ('11111111-2222-4333-8444-555555555555','TEXT',70,'HIGH',
  '["Gift-card payment language","Urgent language","Upfront-fee language"]',
  'heuristic-v1','2026-11-27T12:00:00Z');
