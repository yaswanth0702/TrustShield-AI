CREATE TABLE app_v1.graph_state (
 owner_id UUID PRIMARY KEY REFERENCES app_v1.users(id),
 revision BIGINT NOT NULL DEFAULT 0 CHECK(revision>=0)
);
CREATE TABLE app_v1.graph_links (
 scan_id UUID NOT NULL REFERENCES app_v1.scans(id) ON DELETE CASCADE,
 kind VARCHAR(16) NOT NULL CHECK(kind IN ('DOMAIN','TEMPLATE')),
 fingerprint CHAR(64) NOT NULL CHECK(fingerprint ~ '^[0-9a-f]{64}$'),
 reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(scan_id,kind,fingerprint)
);
CREATE TABLE app_v1.graph_events (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
 owner_id UUID NOT NULL REFERENCES app_v1.graph_state(owner_id),
 revision BIGINT NOT NULL,
 next_publish_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 attempts INTEGER NOT NULL DEFAULT 0,
 completed_at TIMESTAMPTZ,
 UNIQUE(owner_id,revision)
);
CREATE INDEX graph_pending_idx ON app_v1.graph_events(next_publish_at,id) WHERE completed_at IS NULL;
CREATE FUNCTION app_v1.graph_delete_scan() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE rev bigint;
BEGIN
 IF OLD.deleted_at IS NULL AND NEW.deleted_at IS NOT NULL THEN
   PERFORM 1 FROM app_v1.graph_state WHERE owner_id=NEW.owner_id FOR UPDATE;
   DELETE FROM app_v1.graph_links WHERE scan_id=NEW.id;
   IF FOUND THEN
     UPDATE app_v1.graph_state SET revision=revision+1 WHERE owner_id=NEW.owner_id RETURNING revision INTO rev;
     INSERT INTO app_v1.graph_events(owner_id,revision) VALUES(NEW.owner_id,rev);
   END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER graph_scan_deleted AFTER UPDATE OF deleted_at ON app_v1.scans
 FOR EACH ROW EXECUTE FUNCTION app_v1.graph_delete_scan();
