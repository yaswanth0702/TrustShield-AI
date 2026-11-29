package com.trustshield;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.TimeUnit;
import org.neo4j.driver.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import jakarta.annotation.PreDestroy;

@Component
public class GraphProjection {
    private final Driver driver;
    private volatile boolean initialized;
    private static final TransactionConfig TIMEOUT=TransactionConfig.builder().withTimeout(Duration.ofSeconds(5)).build();
    public GraphProjection(@Value("${GRAPH_PASSWORD:}") String password,@Value("${GRAPH_URI:bolt://neo4j:7687}") String uri){
        driver=GraphDatabase.driver(uri,AuthTokens.basic("neo4j",password),
            Config.builder().withConnectionTimeout(2,TimeUnit.SECONDS).withConnectionAcquisitionTimeout(3,TimeUnit.SECONDS)
             .withMaxConnectionPoolSize(4).build());
    }
    private Session session(){return driver.session(SessionConfig.forDatabase("neo4j"));}
    private synchronized void schema(){
        if(initialized)return;
        try(var s=session()){
            s.run("CREATE CONSTRAINT ts_graph_owner IF NOT EXISTS FOR (o:GraphOwner) REQUIRE o.id IS UNIQUE",Map.of(),TIMEOUT).consume();
            s.run("CREATE INDEX ts_graph_scan_owner IF NOT EXISTS FOR (n:ReviewedScan) ON (n.owner)",Map.of(),TIMEOUT).consume();
            s.run("CREATE INDEX ts_graph_entity_owner IF NOT EXISTS FOR (n:ReviewedEntity) ON (n.owner)",Map.of(),TIMEOUT).consume();
        }
        initialized=true;
    }
    public void replace(UUID owner,GraphModels.Snapshot snapshot){
        schema();
        var params=Map.<String,Object>of("owner",owner.toString(),"revision",snapshot.revision(),
            "links",snapshot.links().stream().map(l->Map.of("scan",l.scanId(),"kind",l.kind(),"fingerprint",l.fingerprint())).toList());
        try(var s=session();var tx=s.beginTransaction(TIMEOUT)){
            long previous=tx.run("""
                MERGE (o:GraphOwner {id:$owner}) ON CREATE SET o.revision=-1
                SET o.guard=coalesce(o.guard,0)+1 RETURN o.revision AS revision
                """,params).single().get("revision").asLong();
            if(previous<=snapshot.revision()){
                tx.run("MATCH (n:ReviewedScan {owner:$owner}) DETACH DELETE n",params).consume();
                tx.run("MATCH (n:ReviewedEntity {owner:$owner}) DETACH DELETE n",params).consume();
                tx.run("""
                    UNWIND $links AS link
                    MERGE (s:ReviewedScan {owner:$owner,id:link.scan})
                    MERGE (e:ReviewedEntity {owner:$owner,kind:link.kind,fingerprint:link.fingerprint})
                    MERGE (s)-[:REVIEWED_LINK]->(e)
                    """,params).consume();
                tx.run("MATCH (o:GraphOwner {id:$owner}) SET o.revision=$revision",params).consume();
            }
            tx.commit();
        }
    }
    public Optional<GraphModels.Snapshot> read(UUID owner){
        try(var s=session();var tx=s.beginTransaction(TIMEOUT)){
            var result=tx.run("""
                MATCH (o:GraphOwner {id:$owner})
                OPTIONAL MATCH (s:ReviewedScan {owner:$owner})-[:REVIEWED_LINK]->(e:ReviewedEntity {owner:$owner})
                RETURN o.revision AS revision,s.id AS scan,e.kind AS kind,e.fingerprint AS fingerprint
                ORDER BY scan,kind,fingerprint LIMIT 301
                """,Map.of("owner",owner.toString())).list();
            tx.commit();
            if(result.isEmpty())return Optional.empty();
            long rev=result.get(0).get("revision").asLong();
            if(result.size()>300||result.stream().anyMatch(r->r.get("revision").asLong()!=rev))return Optional.empty();
            var links=result.stream().filter(r->!r.get("scan").isNull()).map(r->new GraphModels.Link(
                r.get("scan").asString(),r.get("kind").asString(),r.get("fingerprint").asString())).toList();
            return Optional.of(new GraphModels.Snapshot(rev,links));
        }
    }
    @PreDestroy public void close(){driver.close();}
}
