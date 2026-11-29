package com.trustshield;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.*;
import org.springframework.http.HttpStatus;
@Repository
public class GraphRepository {
    private final JdbcTemplate db;
    public GraphRepository(JdbcTemplate db){this.db=db;}
    public long revision(UUID owner){
        return db.query("SELECT revision FROM app_v1.graph_state WHERE owner_id=?",(r,n)->r.getLong(1),owner).stream().findFirst().orElse(0L);
    }
    @Transactional
    public long review(UUID owner,UUID scan,List<GraphModels.Link> links){
        if(db.query("SELECT id FROM app_v1.scans WHERE id=? AND owner_id=? AND state='COMPLETED' AND deleted_at IS NULL FOR UPDATE",
           (r,n)->r.getObject(1,UUID.class),scan,owner).isEmpty())throw new ApiException(HttpStatus.NOT_FOUND,"SCAN_NOT_FOUND");
        db.update("INSERT INTO app_v1.graph_state(owner_id) VALUES(?) ON CONFLICT DO NOTHING",owner);
        long current=db.queryForObject("SELECT revision FROM app_v1.graph_state WHERE owner_id=? FOR UPDATE",Long.class,owner);
        var existing=db.query("SELECT scan_id,kind,fingerprint FROM app_v1.graph_links WHERE scan_id=?",
            (r,n)->new GraphModels.Link(r.getString(1),r.getString(2),r.getString(3)),scan);
        if(new HashSet<>(existing).equals(new HashSet<>(links)))return current;
        int count=db.queryForObject("""
           SELECT count(DISTINCT l.scan_id) FROM app_v1.graph_links l JOIN app_v1.scans s ON s.id=l.scan_id
           WHERE s.owner_id=? AND s.id<>? AND s.deleted_at IS NULL
           """,Integer.class,owner,scan);
        if(count>=100&&!links.isEmpty())throw new ApiException(HttpStatus.TOO_MANY_REQUESTS,"GRAPH_LIMIT");
        db.update("DELETE FROM app_v1.graph_links WHERE scan_id=?",scan);
        for(var l:links)db.update("INSERT INTO app_v1.graph_links(scan_id,kind,fingerprint) VALUES(?,?,?)",scan,l.kind(),l.fingerprint());
        return enqueue(owner);
    }
    private long enqueue(UUID owner){
        long rev=db.queryForObject("UPDATE app_v1.graph_state SET revision=revision+1 WHERE owner_id=? RETURNING revision",Long.class,owner);
        db.update("INSERT INTO app_v1.graph_events(owner_id,revision) VALUES(?,?)",owner,rev);
        return rev;
    }
    @Transactional
    public long rebuild(UUID owner){
        if(db.query("SELECT revision FROM app_v1.graph_state WHERE owner_id=? FOR UPDATE",(r,n)->r.getLong(1),owner).isEmpty())return 0;
        return enqueue(owner);
    }
    @Transactional(readOnly=true,isolation=Isolation.REPEATABLE_READ)
    public GraphModels.Snapshot snapshot(UUID owner){
        long rev=revision(owner);
        var links=db.query("""
           SELECT l.scan_id,l.kind,l.fingerprint FROM app_v1.graph_links l JOIN app_v1.scans s ON s.id=l.scan_id
           WHERE s.owner_id=? AND s.deleted_at IS NULL AND s.state='COMPLETED' ORDER BY l.scan_id,l.kind,l.fingerprint LIMIT 301
           """,(r,n)->new GraphModels.Link(r.getString(1),r.getString(2),r.getString(3)),owner);
        if(links.size()>300)throw new IllegalStateException("Graph bounds exceeded");
        return new GraphModels.Snapshot(rev,List.copyOf(links));
    }
    public Optional<GraphModels.Event> nextEvent(){
        return db.query("""
           WITH pick AS (SELECT id FROM app_v1.graph_events WHERE completed_at IS NULL AND next_publish_at<=now()
              ORDER BY next_publish_at,id LIMIT 1 FOR UPDATE SKIP LOCKED)
           UPDATE app_v1.graph_events e SET next_publish_at=now()+interval '10 seconds',attempts=attempts+1
           FROM pick WHERE e.id=pick.id RETURNING e.id,e.owner_id
           """,(r,n)->new GraphModels.Event(r.getObject(1,UUID.class),r.getObject(2,UUID.class))).stream().findFirst();
    }
    public Optional<UUID> pendingOwner(UUID event){
        return db.query("SELECT owner_id FROM app_v1.graph_events WHERE id=? AND completed_at IS NULL",(r,n)->r.getObject(1,UUID.class),event).stream().findFirst();
    }
    public void complete(UUID owner,long revision){
        db.update("UPDATE app_v1.graph_events SET completed_at=now() WHERE owner_id=? AND revision<=? AND completed_at IS NULL",owner,revision);
    }
}
