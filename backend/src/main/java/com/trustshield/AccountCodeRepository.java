package com.trustshield;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class AccountCodeRepository {
    private final JdbcTemplate db;
    public AccountCodeRepository(JdbcTemplate db){this.db=db;}

    public boolean issue(UUID user,String purpose,String hash){
        return db.update("""
            INSERT INTO app_v1.account_codes(user_id,purpose,code_hash,expires_at)
            VALUES(?,?,?,now()+interval '10 minutes')
            ON CONFLICT(user_id,purpose) DO UPDATE SET code_hash=excluded.code_hash,
                expires_at=excluded.expires_at,issued_at=now(),attempts=0
            WHERE app_v1.account_codes.issued_at <= now()-interval '60 seconds'
            """,user,purpose,hash)==1;
    }

    // Return false on wrong guesses so the attempt counter commits.
    @Transactional
    public boolean consume(UUID user,String purpose,String hash,String newPasswordHash,String expectedPasswordHash){
        var account=db.query("SELECT password_hash FROM app_v1.users WHERE id=? AND status='ACTIVE' FOR NO KEY UPDATE",(rs,n)->rs.getString(1),user);
        if(account.isEmpty() || account.getFirst()==null || (expectedPasswordHash!=null && !expectedPasswordHash.equals(account.getFirst())))return false;
        var rows=db.query("""
            SELECT code_hash FROM app_v1.account_codes WHERE user_id=? AND purpose=?
              AND expires_at>now() AND attempts<5 FOR UPDATE
            """,(rs,n)->rs.getString(1),user,purpose);
        if(rows.isEmpty())return false;
        if(!IdempotencyFingerprint.matches(rows.getFirst(),hash)){
            db.update("UPDATE app_v1.account_codes SET attempts=attempts+1 WHERE user_id=? AND purpose=?",user,purpose);
            return false;
        }
        if("VERIFY".equals(purpose)){
            db.update("UPDATE app_v1.users SET email_verified_at=now() WHERE id=? AND status='ACTIVE'",user);
        }else{
            int changed=db.update("UPDATE app_v1.users SET password_hash=? WHERE id=? AND status='ACTIVE' AND password_hash IS NOT NULL",newPasswordHash,user);
            if(changed!=1)return false;
            db.update("UPDATE app_v1.sessions SET revoked_at=now() WHERE user_id=? AND revoked_at IS NULL",user);
        }
        if("RESET".equals(purpose)) db.update("DELETE FROM app_v1.account_codes WHERE user_id=?",user);
        else db.update("DELETE FROM app_v1.account_codes WHERE user_id=? AND purpose=?",user,purpose);
        return true;
    }
}
