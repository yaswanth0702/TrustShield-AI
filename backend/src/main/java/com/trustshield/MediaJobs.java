package com.trustshield;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.OffsetDateTime;
import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class MediaJobs {
    public record Status(UUID id,String state,int attempts,String errorCode,OffsetDateTime createdAt,OffsetDateTime deadline,OffsetDateTime retentionUntil,MediaController.Report report){}
    public record Claim(UUID id,UUID owner,UUID lease,int attempts,byte[] ciphertext){}
    private final JdbcTemplate db;
    private final ObjectMapper mapper;
    public MediaJobs(JdbcTemplate db,ObjectMapper mapper){this.db=db;this.mapper=mapper;}
    private final RowMapper<Status> row=(r,n)->{
        // Report is reconstructed below, outside the row mapper's SQL types.
        return new Status(r.getObject("id",UUID.class),r.getString("state"),r.getInt("attempts"),r.getString("error_code"),
            r.getObject("created_at",OffsetDateTime.class),r.getObject("deadline",OffsetDateTime.class),
            r.getObject("retention_until",OffsetDateTime.class),decode(r.getString("report")));
    };
    private MediaController.Report decode(String json){
        if(json==null)return null;
        try{return mapper.readValue(json,MediaController.Report.class);}
        catch(com.fasterxml.jackson.core.JsonProcessingException e){throw new IllegalStateException("Stored media report unavailable");}
    }
    private String encode(MediaController.Report report){
        try{return mapper.writeValueAsString(report);}
        catch(com.fasterxml.jackson.core.JsonProcessingException e){throw new IllegalStateException("Media report unavailable");}
    }
    private static final String SELECT="SELECT id,state,attempts,error_code,created_at,deadline,retention_until,report::text AS report FROM app_v1.media_jobs WHERE owner_id=? AND retention_until>now()";
    public Status get(UUID owner,UUID id){
        return db.query(SELECT+" AND id=?",row,owner,id).stream().findFirst().orElseThrow(()->new ApiException(HttpStatus.NOT_FOUND,"MEDIA_JOB_NOT_FOUND"));
    }
    public List<Status> list(UUID owner){return db.query(SELECT+" ORDER BY created_at DESC,id DESC LIMIT 20",row,owner);}
    @Transactional
    public Status submit(UUID id,UUID owner,UUID key,String hash,byte[] ciphertext){
        // Serialize admission across accounts to enforce a durable global byte bound.
        db.queryForObject("SELECT id FROM app_v1.media_admission WHERE id=1 FOR UPDATE",Integer.class);
        var existing=db.query("SELECT id,request_hmac FROM app_v1.media_jobs WHERE owner_id=? AND request_key=?",(r,n)->Map.entry(r.getObject(1,UUID.class),r.getString(2)),owner,key);
        if(!existing.isEmpty()){
            if(!IdempotencyFingerprint.matches(hash,existing.getFirst().getValue()))throw new ApiException(HttpStatus.CONFLICT,"IDEMPOTENCY_CONFLICT");
            return get(owner,existing.getFirst().getKey());
        }
        if(!Boolean.TRUE.equals(db.queryForObject("SELECT status='ACTIVE' FROM app_v1.users WHERE id=?",Boolean.class,owner)))
            throw new ApiException(HttpStatus.FORBIDDEN,"ACCOUNT_DISABLED");
        int own=db.queryForObject("SELECT count(*) FROM app_v1.media_jobs WHERE owner_id=? AND state IN ('QUEUED','RUNNING')",Integer.class,owner);
        int all=db.queryForObject("SELECT count(*) FROM app_v1.media_jobs WHERE state IN ('QUEUED','RUNNING')",Integer.class);
        int history=db.queryForObject("SELECT count(*) FROM app_v1.media_jobs WHERE owner_id=?",Integer.class,owner);
        int total=db.queryForObject("SELECT count(*) FROM app_v1.media_jobs",Integer.class);
        if(own>=2||all>=16||history>=100||total>=1000)throw new ApiException(HttpStatus.TOO_MANY_REQUESTS,"MEDIA_QUEUE_LIMIT");
        db.update("INSERT INTO app_v1.media_jobs(id,owner_id,request_key,request_hmac,ciphertext) VALUES(?,?,?,?,?)",id,owner,key,hash,ciphertext);
        return get(owner,id);
    }
    public void delete(UUID owner,UUID id){
        if(db.update("DELETE FROM app_v1.media_jobs WHERE owner_id=? AND id=?",owner,id)==0)
            throw new ApiException(HttpStatus.NOT_FOUND,"MEDIA_JOB_NOT_FOUND");
    }
    // Job row doubles as a transactional outbox; the broker only sees an opaque job UUID.
    public Optional<UUID> nextEvent(){
        return db.query("""
            WITH pick AS (SELECT id FROM app_v1.media_jobs WHERE state='QUEUED' AND NOT ready AND next_publish<=now() AND deadline>now()
              ORDER BY next_publish,id LIMIT 1 FOR UPDATE SKIP LOCKED)
            UPDATE app_v1.media_jobs j SET next_publish=now()+interval '10 seconds'
            FROM pick WHERE j.id=pick.id RETURNING j.id
            """,(r,n)->r.getObject(1,UUID.class)).stream().findFirst();
    }
    public void accept(UUID id){db.update("UPDATE app_v1.media_jobs SET ready=true WHERE id=? AND state='QUEUED' AND ciphertext IS NOT NULL",id);}
    @Transactional
    public Optional<Claim> claim(){
        var rows=db.query("""
            SELECT j.id,j.owner_id,j.attempts,j.ciphertext FROM app_v1.media_jobs j JOIN app_v1.users u ON u.id=j.owner_id
            WHERE j.state='QUEUED' AND j.ready AND j.available_at<=now() AND j.deadline>now() AND j.attempts<3 AND u.status='ACTIVE'
            ORDER BY j.created_at,j.id LIMIT 1 FOR UPDATE OF j SKIP LOCKED
            """,(r,n)->new Claim(r.getObject(1,UUID.class),r.getObject(2,UUID.class),UUID.randomUUID(),r.getInt(3)+1,r.getBytes(4)));
        if(rows.isEmpty())return Optional.empty();
        var c=rows.getFirst();
        db.update("UPDATE app_v1.media_jobs SET state='RUNNING',attempts=?,lease=?,lease_until=now()+interval '90 seconds' WHERE id=?",c.attempts(),c.lease(),c.id());
        return Optional.of(c);
    }
    public void complete(Claim c,MediaController.Report report){
        db.update("""
            UPDATE app_v1.media_jobs j SET state='COMPLETED',ciphertext=NULL,lease=NULL,lease_until=NULL,report=CAST(? AS jsonb),error_code=NULL
            WHERE j.id=? AND j.state='RUNNING' AND j.lease=? AND j.lease_until>now() AND j.deadline>now()
              AND EXISTS(SELECT 1 FROM app_v1.users u WHERE u.id=j.owner_id AND u.status='ACTIVE')
            """,encode(report),c.id(),c.lease());
    }
    public void fail(Claim c,String code,boolean retry){
        if(retry&&c.attempts()<3){
            db.update("""
                UPDATE app_v1.media_jobs SET state='QUEUED',lease=NULL,lease_until=NULL,available_at=now()+?*interval '1 second',error_code=?
                WHERE id=? AND state='RUNNING' AND lease=? AND lease_until>now() AND deadline>now()
                """,c.attempts()*5,code,c.id(),c.lease());
        }else{
            db.update("""
                UPDATE app_v1.media_jobs SET state='FAILED',ciphertext=NULL,lease=NULL,lease_until=NULL,error_code=?
                WHERE id=? AND state='RUNNING' AND lease=? AND lease_until>now() AND deadline>now()
                """,code,c.id(),c.lease());
        }
    }
    @Transactional
    public void recover(){
        db.update("""
            UPDATE app_v1.media_jobs j SET state=CASE WHEN deadline<=now() THEN 'EXPIRED' ELSE 'FAILED' END,
              ciphertext=NULL,lease=NULL,lease_until=NULL,error_code=CASE WHEN deadline<=now() THEN 'DEADLINE_EXCEEDED' ELSE 'ACCOUNT_DISABLED' END
            WHERE state IN ('QUEUED','RUNNING') AND (deadline<=now() OR NOT EXISTS(SELECT 1 FROM app_v1.users u WHERE u.id=j.owner_id AND u.status='ACTIVE'))
            """);
        db.update("""
            UPDATE app_v1.media_jobs SET state=CASE WHEN attempts>=3 THEN 'FAILED' ELSE 'QUEUED' END,
              ciphertext=CASE WHEN attempts>=3 THEN NULL ELSE ciphertext END,lease=NULL,lease_until=NULL,
              available_at=now(),error_code='LEASE_EXPIRED'
            WHERE state='RUNNING' AND lease_until<=now()
            """);
        db.update("DELETE FROM app_v1.media_jobs WHERE retention_until<=now()");
    }
}
