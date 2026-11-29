package com.trustshield;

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
public class ScanRepository implements ScanStore {
    private final JdbcTemplate db;
    private final com.fasterxml.jackson.databind.ObjectMapper json=new com.fasterxml.jackson.databind.ObjectMapper();
    public ScanRepository(JdbcTemplate db) { this.db=db; }
    record Stored(UUID id,UUID assessment,String kind,Integer score,String level,String method,
                  OffsetDateTime created,String fingerprint,String riskJson) {}
    private static final String SELECT = """
        SELECT s.id,a.id AS assessment_id,s.kind,a.score,a.level,a.method,s.created_at,s.request_hmac,a.risk_report::text AS risk_json
        FROM app_v1.scans s JOIN app_v1.assessments a ON a.scan_id=s.id
        WHERE s.owner_id=? AND s.deleted_at IS NULL AND a.policy_version IN ('sync-preview-v1','risk-aggregation-v1')
        """;
    private List<Stored> find(String sql,Object... args) {
        return db.query(sql,(rs,n)->new Stored(rs.getObject("id",UUID.class),rs.getObject("assessment_id",UUID.class),
            rs.getString("kind"),rs.getObject("score",Integer.class),rs.getString("level"),rs.getString("method"),
            rs.getObject("created_at",OffsetDateTime.class),rs.getString("request_hmac"),rs.getString("risk_json")),args);
    }
    private ScanModels.Result result(Stored s) {
        List<String> evidence=db.queryForList("SELECT detail FROM app_v1.evidence WHERE assessment_id=? ORDER BY position",
            String.class,s.assessment());
        RiskReport report=null;
        if(s.riskJson()!=null){
            try{report=json.readValue(s.riskJson(),RiskReport.class);}
            catch(com.fasterxml.jackson.core.JsonProcessingException ex){throw new IllegalStateException("Stored risk report invalid");}
            evidence=RiskAggregationPolicy.flatten(report);
        }
        return new ScanModels.Result(s.id(),s.kind(),s.score(),s.level(),evidence,s.method(),s.created(),report);
    }
    @Transactional(readOnly=true)
    public Optional<ScanModels.Result> findById(UUID owner,UUID id) {
        return find(SELECT+" AND s.id=?",owner,id).stream().findFirst().map(this::result);
    }
    @Transactional(readOnly=true)
    public List<ScanModels.Result> history(UUID owner,int limit) {
        return find(SELECT+" ORDER BY s.created_at DESC,s.id DESC LIMIT ?",owner,limit).stream().map(this::result).toList();
    }
    @Transactional(readOnly=true)
    public Optional<ScanModels.Result> replay(UUID owner,String key,String fingerprint) {
        return find(SELECT+" AND s.idempotency_key=?",owner,key).stream().findFirst().map(s->{
            if (!IdempotencyFingerprint.matches(s.fingerprint(),fingerprint))
                throw new ApiException(HttpStatus.CONFLICT,"IDEMPOTENCY_CONFLICT");
            return result(s);
        });
    }
    @Transactional
    public ScanModels.Result save(UUID owner,String kind,ScanModels.Detection detection,String key,String fingerprint) {
        UUID id=UUID.randomUUID();
        int inserted=db.update("""
            INSERT INTO app_v1.scans(id,owner_id,kind,state,idempotency_key,request_hmac,deadline_at)
            VALUES(?,?,?,'COMPLETED',?,?,now()+interval '1 hour')
            ON CONFLICT(owner_id,idempotency_key) DO NOTHING
            """,id,owner,kind,key,fingerprint);
        if (inserted==0) return replay(owner,key,fingerprint)
            .orElseThrow(()->new ApiException(HttpStatus.CONFLICT,"IDEMPOTENCY_CONFLICT"));
        writeAssessment(id,kind,detection);
        return findById(owner,id).orElseThrow();
    }
    // Caller owns the transaction and scan row.
    public void writeAssessment(UUID id,String kind,ScanModels.Detection detection) {
        UUID assessment=UUID.randomUUID();
        if(detection.riskReport()!=null){
            writeCombined(id,assessment,detection.riskReport());
            return;
        }
        boolean inconclusive="INCONCLUSIVE".equals(detection.level());
        String scoreKind=inconclusive?"NONE":("SMS".equals(kind)?"SPAM_MODEL_UNCALIBRATED":"URL_ML".equals(kind)?"PHISHING_MODEL_UNCALIBRATED":"HEURISTIC");
        db.update("""
            INSERT INTO app_v1.assessments(id,scan_id,policy_version,status,score,score_kind,level,method)
            VALUES(?,?,'sync-preview-v1',?,?,?,?,?)
            """,assessment,id,inconclusive?"INCONCLUSIVE":"AVAILABLE",
            inconclusive?null:detection.score(),scoreKind,detection.level(),detection.method());
        for(int i=0;i<detection.evidence().size();i++)
            db.update("""
                INSERT INTO app_v1.evidence(id,assessment_id,position,code,source,source_version,detail)
                VALUES(?,?,?,'DETECTOR_SIGNAL','local-detector',?,?)
                """,UUID.randomUUID(),assessment,i,detection.method(),detection.evidence().get(i));
    }
    private void writeCombined(UUID id,UUID assessment,RiskReport report){
        String serialized;
        try{serialized=json.writeValueAsString(report);}
        catch(com.fasterxml.jackson.core.JsonProcessingException ex){throw new IllegalStateException("Risk report serialization failed");}
        db.update("""
            INSERT INTO app_v1.assessments(id,scan_id,policy_version,status,score,score_kind,level,method,risk_report)
            VALUES(?,?,?,?,NULL,'NONE',?,?,CAST(? AS jsonb))
            """,assessment,id,report.policyVersion(),report.status(),report.level(),report.policyVersion(),serialized);
        int position=0;
        for(var component:report.components()){
            for(String detail:component.evidence())
                db.update("""
                    INSERT INTO app_v1.evidence(id,assessment_id,position,code,source,source_version,observed_at,detail)
                    VALUES(?,?,?,'DETECTOR_SIGNAL',?,?,?,?)
                    """,UUID.randomUUID(),assessment,position++,component.detector(),component.method(),
                    OffsetDateTime.parse(component.observedAt()),detail);
        }
    }
    @Transactional
    public boolean delete(UUID owner,UUID id) {
        // Retain minimal tombstone and idempotency key to prevent recreation; erase evidence and assessment.
        int changed=db.update("""
            UPDATE app_v1.scans SET deleted_at=now(),updated_at=now(),version=version+1
            WHERE owner_id=? AND id=? AND deleted_at IS NULL AND state='COMPLETED'
            """,owner,id);
        if(changed==1) db.update("DELETE FROM app_v1.assessments WHERE scan_id=?",id);
        return changed==1;
    }
}
