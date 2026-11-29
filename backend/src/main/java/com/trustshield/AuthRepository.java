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
    private final boolean verificationRequired;
    public AuthRepository(JdbcTemplate db,@org.springframework.beans.factory.annotation.Value("${trustshield.mail.enabled:false}") boolean verificationRequired) { this.db = db; this.verificationRequired=verificationRequired; }

    record Account(UUID id,String email,String passwordHash,String role,String status,String fullName,boolean emailVerified) {}
    record Session(UUID id,UUID userId,String hash,OffsetDateTime expires,OffsetDateTime revoked,String status) {}
    record Rotation(UUID userId,UUID sessionId) {}

    public Optional<Account> accountByEmail(String email) {
        return db.query("SELECT id,email_normalized,password_hash,role,status,full_name,email_verified_at FROM app_v1.users WHERE email_normalized=?",
            (rs,n)->new Account(rs.getObject("id",UUID.class),rs.getString("email_normalized"),
                rs.getString("password_hash"),rs.getString("role"),rs.getString("status"),rs.getString("full_name"),rs.getObject("email_verified_at")!=null),email).stream().findFirst();
    }

    public boolean register(UUID id,String email,String passwordHash,String name,boolean accepted) {
        return db.update("""
            INSERT INTO app_v1.users(id,email_normalized,password_hash,role,status,full_name,accepted_terms_version,accepted_terms_at)
            VALUES (?,?,?,'USER','ACTIVE',?,CASE WHEN ? THEN 'local-v1' ELSE NULL END,CASE WHEN ? THEN now() ELSE NULL END) ON CONFLICT (email_normalized) DO NOTHING
            """,id,email,passwordHash,name,accepted,accepted)==1;
    }

    @Transactional
    public boolean createSession(UUID user,UUID session,String hash,String expectedPasswordHash) {
        var current=db.query("SELECT password_hash FROM app_v1.users WHERE id=? FOR NO KEY UPDATE",(rs,n)->rs.getString(1),user);
        if(current.isEmpty() || !expectedPasswordHash.equals(current.getFirst()))return false;
        return db.update("""
            INSERT INTO app_v1.sessions(id,user_id,refresh_token_hash,expires_at)
            SELECT ?,id,?,now()+interval '7 days' FROM app_v1.users WHERE id=? AND status='ACTIVE' AND (NOT ? OR email_verified_at IS NOT NULL)
            """,session,hash,user,verificationRequired)==1;
    }

    public Optional<Account> activeSession(UUID user,UUID session) {
        return db.query("""
            SELECT u.id,u.email_normalized,u.role,u.status,u.full_name,u.email_verified_at FROM app_v1.users u
            JOIN app_v1.sessions s ON s.user_id=u.id
            WHERE u.id=? AND s.id=? AND u.status='ACTIVE' AND s.revoked_at IS NULL AND s.expires_at>now() AND (NOT ? OR u.email_verified_at IS NOT NULL)
            """,(rs,n)->new Account(rs.getObject("id",UUID.class),rs.getString("email_normalized"),
            null,rs.getString("role"),rs.getString("status"),rs.getString("full_name"),rs.getObject("email_verified_at")!=null),user,session,verificationRequired).stream().findFirst();
    }

    // Lock the session row. Reuse of a previously consumed token revokes the entire family.
    // Return empty rather than throwing on reuse so the revocation transaction commits.
    @Transactional
    public Optional<Rotation> rotate(UUID session,String presentedHash,String nextHash) {
        var row = db.query("""
            SELECT s.id,s.user_id,s.refresh_token_hash,s.expires_at,s.revoked_at,u.status
            FROM app_v1.sessions s JOIN app_v1.users u ON u.id=s.user_id
            WHERE s.id=? AND (NOT ? OR u.email_verified_at IS NOT NULL) FOR UPDATE OF s
            """,(rs,n)->new Session(rs.getObject("id",UUID.class),rs.getObject("user_id",UUID.class),
            rs.getString("refresh_token_hash"),rs.getObject("expires_at",OffsetDateTime.class),
            rs.getObject("revoked_at",OffsetDateTime.class),rs.getString("status")),session,verificationRequired).stream().findFirst();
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

    public void updateName(UUID user,String name) {
        db.update("UPDATE app_v1.users SET full_name=? WHERE id=? AND status='ACTIVE'",name,user);
    }

    public void revoke(UUID user,UUID session) {
        db.update("UPDATE app_v1.sessions SET revoked_at=now() WHERE id=? AND user_id=? AND revoked_at IS NULL",session,user);
    }
}
