package com.trustshield;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public class ScanRepository {
    private final JdbcTemplate db;
    private final ObjectMapper json;

    public ScanRepository(JdbcTemplate db, ObjectMapper json) {
        this.db = db;
        this.json = json;
    }

    record Stored(UUID id, String kind, int score, String level, String method,
                  OffsetDateTime created, String fingerprint) {}

    private List<Stored> find(String sql, Object... args) {
        return db.query(sql, (rs, row) -> new Stored(rs.getObject("id", UUID.class),
            rs.getString("kind"), rs.getInt("score"), rs.getString("level"),
            rs.getString("method"), rs.getObject("created_at", OffsetDateTime.class),
            rs.getString("request_hmac")), args);
    }

    private ScanController.Result result(Stored s) {
        List<String> evidence = db.queryForList(
            "SELECT detail FROM public.scan_evidence WHERE scan_id=? ORDER BY position",
            String.class, s.id());
        return new ScanController.Result(s.id(), s.kind(), s.score(), s.level(), evidence,
            s.method(), s.created());
    }

    @Transactional(readOnly = true)
    public Optional<ScanController.Result> findById(UUID id) {
        return find("SELECT * FROM public.scans WHERE id=?", id).stream().findFirst().map(this::result);
    }

    @Transactional(readOnly = true)
    public Optional<ScanController.Result> replay(String key, String fingerprint) {
        if (key == null) return Optional.empty();
        return find("SELECT * FROM public.scans WHERE idempotency_key=?", key).stream().findFirst()
            .map(s -> {
                if (!IdempotencyFingerprint.matches(s.fingerprint(), fingerprint))
                    throw new ResponseStatusException(HttpStatus.CONFLICT, "Idempotency key reused for different input");
                return result(s);
            });
    }

    // The remote detector runs before this transaction. Unique-key conflicts wait for the winner.
    @Transactional
    public ScanController.Result save(String kind, ScanController.Detection detection,
                                      String key, String fingerprint) {
        UUID id = UUID.randomUUID();
        String legacyEvidence;
        try {
            legacyEvidence = json.writeValueAsString(detection.evidence());
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("Cannot serialize evidence", e);
        }
        int inserted = db.update("""
            INSERT INTO public.scans(id,kind,score,level,evidence,method,idempotency_key,request_hmac)
            VALUES(?,?,?,?,?,?,?,?) ON CONFLICT (idempotency_key) DO NOTHING
            """, id, kind, detection.score(), detection.level(), legacyEvidence,
            detection.method(), key, fingerprint);
        if (inserted == 0) {
            return replay(key, fingerprint).orElseThrow(() -> new IllegalStateException("Missing winning scan"));
        }
        for (int i = 0; i < detection.evidence().size(); i++) {
            db.update("INSERT INTO public.scan_evidence(scan_id,position,detail) VALUES(?,?,?)",
                id, i, detection.evidence().get(i));
        }
        return findById(id).orElseThrow();
    }
}
