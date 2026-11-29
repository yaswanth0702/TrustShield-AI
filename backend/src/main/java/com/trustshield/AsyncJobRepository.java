package com.trustshield;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;

@Repository
public class AsyncJobRepository {
    private final JdbcTemplate db;
    private final ScanRepository scans;
    public AsyncJobRepository(JdbcTemplate db,ScanRepository scans){this.db=db;this.scans=scans;}
    private static final String SELECT="""
        SELECT s.id,s.kind,s.state,s.created_at,s.deadline_at,s.request_hmac,j.attempts,j.priority,j.error_code
        FROM app_v1.scans s JOIN app_v1.async_jobs j ON j.scan_id=s.id WHERE s.owner_id=?
        """;
    private static final RowMapper<AsyncModels.Status> STATUS=(r,n)->new AsyncModels.Status(
        r.getObject("id",UUID.class),r.getString("kind"),r.getString("state"),r.getInt("attempts"),
        r.getInt("priority"),r.getString("error_code"),r.getObject("created_at",OffsetDateTime.class),
        r.getObject("deadline_at",OffsetDateTime.class));
    public Optional<AsyncModels.Status> get(UUID owner,UUID id){
        return db.query(SELECT+" AND s.id=?",STATUS,owner,id).stream().findFirst();
    }
    public List<AsyncModels.Status> list(UUID owner){
        return db.query(SELECT+" ORDER BY s.created_at DESC,s.id DESC LIMIT 20",STATUS,owner);
    }
    public Optional<AsyncModels.Status> replay(UUID owner,String key,String hash,int priority){
        return db.query(SELECT+" AND s.idempotency_key=?",(r,n)->{
            if(!IdempotencyFingerprint.matches(r.getString("request_hmac"),hash)||r.getInt("priority")!=priority)
                throw new ApiException(HttpStatus.CONFLICT,"IDEMPOTENCY_CONFLICT");
            return STATUS.mapRow(r,n);
        },owner,key).stream().findFirst();
    }
    @Transactional
    public AsyncModels.Status submit(UUID id,UUID owner,String kind,String key,String hash,int priority,byte[] ciphertext){
        // Serialize admission per owner; cap durable pending inputs even if Redis is reset.
        db.queryForObject("SELECT id FROM app_v1.users WHERE id=? FOR NO KEY UPDATE",UUID.class,owner);
        var existing=replay(owner,key,hash,priority);
        if(existing.isPresent())return existing.get();
        Integer count=db.queryForObject("""
            SELECT count(*) FROM app_v1.scans s JOIN app_v1.async_jobs j ON j.scan_id=s.id
            WHERE s.owner_id=? AND s.state IN ('QUEUED','RUNNING')
            """,Integer.class,owner);
        if(count>=20)throw new ApiException(HttpStatus.TOO_MANY_REQUESTS,"QUEUE_LIMIT");
        int inserted=db.update("""
            INSERT INTO app_v1.scans(id,owner_id,kind,state,idempotency_key,request_hmac,deadline_at)
            VALUES(?,?,?,'QUEUED',?,?,now()+interval '15 minutes') ON CONFLICT(owner_id,idempotency_key) DO NOTHING
            """,id,owner,kind,key,hash);
        if(inserted==0)return replay(owner,key,hash,priority).orElseThrow(()->new ApiException(HttpStatus.CONFLICT,"IDEMPOTENCY_CONFLICT"));
        db.update("INSERT INTO app_v1.async_jobs(scan_id,ciphertext,priority) VALUES(?,?,?)",id,ciphertext,priority);
        event(id,"ASYNC_SCAN");
        return get(owner,id).orElseThrow();
    }
    private void event(UUID id,String type){
        db.update("INSERT INTO app_v1.outbox_events(id,scan_id,event_type) VALUES(?,?,?)",UUID.randomUUID(),id,type);
    }

    // Claim an outbox row with a retry timestamp before doing network I/O.
    public Optional<AsyncModels.Event> nextEvent(){
        return db.query("""
            WITH pick AS (
              SELECT o.id FROM app_v1.outbox_events o JOIN app_v1.scans s ON s.id=o.scan_id
              WHERE o.published_at IS NULL AND o.next_publish_at<=now()
                AND (o.event_type='ASYNC_FAILED' OR (o.event_type='ASYNC_SCAN' AND s.state='QUEUED'))
              ORDER BY o.next_publish_at,o.id LIMIT 1 FOR UPDATE OF o SKIP LOCKED
            )
            UPDATE app_v1.outbox_events o SET next_publish_at=now()+interval '10 seconds',attempts=attempts+1
            FROM pick WHERE o.id=pick.id RETURNING o.id,o.event_type
            """,(r,n)->new AsyncModels.Event(r.getObject("id",UUID.class),r.getString("event_type"))).stream().findFirst();
    }
    public void markDeadLetterSent(UUID event){
        db.update("UPDATE app_v1.outbox_events SET published_at=now() WHERE id=? AND event_type='ASYNC_FAILED' AND published_at IS NULL",event);
    }
    @Transactional
    public void acceptEvent(UUID event){
        var ids=db.query("SELECT scan_id FROM app_v1.outbox_events WHERE id=? AND event_type='ASYNC_SCAN' FOR UPDATE",
            (r,n)->r.getObject(1,UUID.class),event);
        if(ids.isEmpty())return;
        if(db.update("INSERT INTO app_v1.processed_events(consumer_id,event_id) VALUES('async-dispatch-v1',?) ON CONFLICT DO NOTHING",event)==0)return;
        db.update("UPDATE app_v1.async_jobs SET ready=true WHERE scan_id=? AND ciphertext IS NOT NULL",ids.getFirst());
        db.update("UPDATE app_v1.outbox_events SET published_at=now() WHERE id=?",event);
    }
    @Transactional
    public Optional<AsyncModels.Claim> claim(){
        // Lock scan and job together; lower numeric rank is higher priority. Age wins over later arrivals.
        var rows=db.query("""
            SELECT s.id,s.owner_id,s.kind,j.ciphertext,j.attempts FROM app_v1.scans s JOIN app_v1.async_jobs j ON j.scan_id=s.id
            JOIN app_v1.users u ON u.id=s.owner_id
            WHERE s.state='QUEUED' AND j.ready AND j.available_at<=now() AND s.deadline_at>now()
              AND j.attempts<3 AND u.status='ACTIVE'
            ORDER BY s.created_at+j.priority*interval '2 seconds',s.id LIMIT 1 FOR UPDATE OF s,j SKIP LOCKED
            """,(r,n)->new AsyncModels.Claim(r.getObject("id",UUID.class),r.getObject("owner_id",UUID.class),
            r.getString("kind"),r.getBytes("ciphertext"),UUID.randomUUID(),r.getInt("attempts")+1));
        if(rows.isEmpty())return Optional.empty();
        var c=rows.getFirst();
        db.update("UPDATE app_v1.async_jobs SET attempts=?,lease_token=?,lease_until=now()+interval '60 seconds' WHERE scan_id=?",c.attempts(),c.lease(),c.id());
        db.update("UPDATE app_v1.scans SET state='RUNNING',updated_at=now(),version=version+1 WHERE id=?",c.id());
        return Optional.of(c);
    }
    private boolean ownsLease(AsyncModels.Claim c){
        return !db.query("""
            SELECT s.id FROM app_v1.scans s JOIN app_v1.async_jobs j ON j.scan_id=s.id
            WHERE s.id=? AND s.state='RUNNING' AND j.lease_token=? AND j.lease_until>now()
                AND s.deadline_at>now() FOR UPDATE OF s,j
            """,(r,n)->r.getObject(1,UUID.class),c.id(),c.lease()).isEmpty();
    }
    @Transactional
    public void complete(AsyncModels.Claim c,ScanModels.Detection result){
        if(!ownsLease(c))return;
        Boolean active=db.queryForObject("SELECT status='ACTIVE' FROM app_v1.users WHERE id=?",Boolean.class,c.owner());
        if(!Boolean.TRUE.equals(active)){terminal(c.id(),"FAILED","ACCOUNT_DISABLED");return;}
        scans.writeAssessment(c.id(),c.kind(),result);
        terminal(c.id(),"COMPLETED",null);
    }
    @Transactional
    public void fail(AsyncModels.Claim c,String code,boolean retry){
        if(!ownsLease(c))return;
        if(retry&&c.attempts()<3){
            db.update("UPDATE app_v1.async_jobs SET lease_token=NULL,lease_until=NULL,available_at=now()+?*interval '1 second',error_code=? WHERE scan_id=?",c.attempts()*5,code,c.id());
            db.update("UPDATE app_v1.scans SET state='QUEUED',updated_at=now(),version=version+1 WHERE id=?",c.id());
        }else terminal(c.id(),"FAILED",code);
    }
    private void terminal(UUID id,String state,String code){
        db.update("UPDATE app_v1.async_jobs SET ciphertext=NULL,lease_token=NULL,lease_until=NULL,error_code=? WHERE scan_id=?",code,id);
        db.update("UPDATE app_v1.scans SET state=?,updated_at=now(),version=version+1 WHERE id=?",state,id);
        if(!"COMPLETED".equals(state))event(id,"ASYNC_FAILED");
    }
    @Transactional
    public void recover(){
        var rows=db.query("""
            SELECT s.id,s.state,j.attempts,(s.deadline_at<=now()) AS expired,(u.status<>'ACTIVE') AS disabled
            FROM app_v1.scans s JOIN app_v1.async_jobs j ON j.scan_id=s.id JOIN app_v1.users u ON u.id=s.owner_id
            WHERE s.state IN ('QUEUED','RUNNING') AND (s.deadline_at<=now() OR u.status<>'ACTIVE'
                OR (s.state='RUNNING' AND j.lease_until<=now()))
            ORDER BY s.deadline_at LIMIT 100 FOR UPDATE OF s,j SKIP LOCKED
            """,(r,n)->new Object[]{r.getObject("id",UUID.class),r.getInt("attempts"),r.getBoolean("expired"),r.getBoolean("disabled")});
        for(var row:rows){
            UUID id=(UUID)row[0];
            if((boolean)row[2]||(boolean)row[3]||(int)row[1]>=3)
                terminal(id,(boolean)row[2]?"EXPIRED":"FAILED",(boolean)row[2]?"DEADLINE_EXCEEDED":(boolean)row[3]?"ACCOUNT_DISABLED":"LEASE_EXHAUSTED");
            else{
                db.update("UPDATE app_v1.async_jobs SET lease_token=NULL,lease_until=NULL,available_at=now(),error_code='LEASE_EXPIRED' WHERE scan_id=?",id);
                db.update("UPDATE app_v1.scans SET state='QUEUED',updated_at=now(),version=version+1 WHERE id=?",id);
            }
        }
    }
}
