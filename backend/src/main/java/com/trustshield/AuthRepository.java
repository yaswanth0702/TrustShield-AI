package com.trustshield;

import java.time.OffsetDateTime;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class AuthRepository {
    private final JdbcTemplate db;
    public AuthRepository(JdbcTemplate db) { this.db = db; }

    record Account(UUID id,String email,String passwordHash,String role,String status) {}
    record Session(UUID id,UUID userId,String hash,OffsetDateTime expires,OffsetDateTime revoked,String status) {}
    record Rotation(UUID userId,UUID sessionId) {}

    public Optional<Account> accountByEmail(String email) {
        return db.query("SELECT id,email_normalized,password_hash,role,status FROM app_v1.users WHERE email_normalized=?",
            (rs,n)->new Account(rs.getObject("id",UUID.class),rs.getString("email_normalized"),
                rs.getString("password_hash"),rs.getString("role"),rs.getString("status")),email).stream().findFirst();
    }

    public boolean register(UUID id,String email,String passwordHash) {
        return db.update("""
            INSERT INTO app_v1.users(id,email_normalized,password_hash,role,status)
            VALUES (?,?,?,'USER','ACTIVE') ON CONFLICT (email_normalized) DO NOTHING
            """,id,email,passwordHash)==1;
    }

    public boolean createSession(UUID user,UUID session,String hash) {
        return db.update("""
            INSERT INTO app_v1.sessions(id,user_id,refresh_token_hash,expires_at)
            SELECT ?,id,?,now()+interval '7 days' FROM app_v1.users WHERE id=? AND status='ACTIVE'
            """,session,hash,user)==1;
    }

    public Optional<Account> activeSession(UUID user,UUID session) {
        return db.query("""
            SELECT u.id,u.email_normalized,u.role,u.status FROM app_v1.users u
            JOIN app_v1.sessions s ON s.user_id=u.id
            WHERE u.id=? AND s.id=? AND u.status='ACTIVE' AND s.revoked_at IS NULL AND s.expires_at>now()
            """,(rs,n)->new Account(rs.getObject("id",UUID.class),rs.getString("email_normalized"),
            null,rs.getString("role"),rs.getString("status")),user,session).stream().findFirst();
    }

    // Lock the session row. Reuse of a previously consumed token revokes the entire family.
    // Return empty rather than throwing on reuse so the revocation transaction commits.
    @Transactional
    public Optional<Rotation> rotate(UUID session,String presentedHash,String nextHash) {
        var row = db.query("""
            SELECT s.id,s.user_id,s.refresh_token_hash,s.expires_at,s.revoked_at,u.status
            FROM app_v1.sessions s JOIN app_v1.users u ON u.id=s.user_id
            WHERE s.id=? FOR UPDATE OF s
            """,(rs,n)->new Session(rs.getObject("id",UUID.class),rs.getObject("user_id",UUID.class),
            rs.getString("refresh_token_hash"),rs.getObject("expires_at",OffsetDateTime.class),
            rs.getObject("revoked_at",OffsetDateTime.class),rs.getString("status")),session).stream().findFirst();
        if (row.isEmpty()) return Optional.empty();
        Session s=row.get();
        if (s.revoked()!=null || !s.expires().isAfter(OffsetDateTime.now()) || !"ACTIVE".equals(s.status()))
            return Optional.empty();
        if (!IdempotencyFingerprint.matches(s.hash(),presentedHash)) {
            Boolean used=db.queryForObject("SELECT EXISTS(SELECT 1 FROM app_v1.used_refresh_tokens WHERE token_hash=? AND session_id=?)",
                Boolean.class,presentedHash,session);
            if (Boolean.TRUE.equals(used)) db.update("UPDATE app_v1.sessions SET revoked_at=now() WHERE id=? AND revoked_at IS NULL",session);
            return Optional.empty();
        }
        db.update("INSERT INTO app_v1.used_refresh_tokens(token_hash,session_id) VALUES (?,?)",s.hash(),session);
        db.update("UPDATE app_v1.sessions SET refresh_token_hash=? WHERE id=?",nextHash,session);
        return Optional.of(new Rotation(s.userId(),session));
    }

    public void revoke(UUID user,UUID session) {
        db.update("UPDATE app_v1.sessions SET revoked_at=now() WHERE id=? AND user_id=? AND revoked_at IS NULL",session,user);
    }
}
