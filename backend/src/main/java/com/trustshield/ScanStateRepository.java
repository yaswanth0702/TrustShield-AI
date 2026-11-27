package com.trustshield;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

// Foundation for Phase 6. Not exposed by the unauthenticated preview.
@Repository
public class ScanStateRepository {
    private final JdbcTemplate db;
    public ScanStateRepository(JdbcTemplate db) { this.db = db; }

    public enum State { QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED, EXPIRED }

    static boolean allowed(State from, State to) {
        return switch (from) {
            case QUEUED -> to == State.RUNNING || to == State.CANCELLED || to == State.EXPIRED;
            case RUNNING -> to == State.QUEUED || to == State.COMPLETED || to == State.FAILED ||
                to == State.CANCELLED || to == State.EXPIRED;
            default -> false;
        };
    }

    // Compare-and-set on owner, version and current state. Zero means stale or inaccessible.
    // Future orchestration must include attempt-token checks and same-transaction outbox writes.
    public boolean transition(UUID owner, UUID scan, long expectedVersion, State from, State to) {
        if (!allowed(from, to) || expectedVersion < 0)
            throw new IllegalArgumentException("Invalid transition");
        return db.update("""
            UPDATE app_v1.scans SET state=?, version=version+1, updated_at=now()
            WHERE owner_id=? AND id=? AND version=? AND state=? AND deleted_at IS NULL
            """, to.name(), owner, scan, expectedVersion, from.name()) == 1;
    }
}
