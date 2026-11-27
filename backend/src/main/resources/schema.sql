CREATE TABLE IF NOT EXISTS scans (
  id UUID PRIMARY KEY,
  kind VARCHAR(8) NOT NULL,
  score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
  level VARCHAR(32) NOT NULL,
  evidence TEXT NOT NULL,
  method VARCHAR(40) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS scans_created_at_idx ON scans(created_at);
