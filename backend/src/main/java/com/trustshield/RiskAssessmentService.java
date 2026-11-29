package com.trustshield;

import java.util.List;
import java.util.Set;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

@Service
public class RiskAssessmentService {
    private static final Set<String> RULE_LEVELS=Set.of("HIGH","REVIEW","LIMITED_SIGNALS");
    private static final Set<String> SMS_LEVELS=Set.of("SPAM_SIGNALS","LIMITED_SPAM_SIGNALS","INCONCLUSIVE");

    public ScanModels.Detection validate(String type,ScanModels.Detection result) {
        if(RiskAggregationPolicy.combined(type))return validateCombined(type,result);
        if(result==null||result.riskReport()!=null||result.score()==null||result.score()<0||result.score()>100||
           result.evidence()==null||result.evidence().size()>100||
           result.evidence().stream().anyMatch(e->e==null||e.isBlank()||e.length()>1000)||
           result.level()==null||result.method()==null)throw invalid();
        int score=result.score();
        if("SMS".equals(type)){
            if(!SMS_LEVELS.contains(result.level())||!("sms-nb-v1".equals(result.method())||result.method().matches("sms-ml-[0-9a-f]{20}")))throw invalid();
            if("INCONCLUSIVE".equals(result.level())){
                if(score!=0)throw invalid();
            }else if(!result.level().equals(score>=50?"SPAM_SIGNALS":"LIMITED_SPAM_SIGNALS"))throw invalid();
        }else if("URL_ML".equals(type)){
            if(!result.method().matches("url-ml-[0-9a-f]{20}")||
               !result.level().equals(score>=50?"PHISHING_SIGNALS":"LIMITED_PHISHING_SIGNALS"))throw invalid();
        }else{
            if(!RULE_LEVELS.contains(result.level())||!Set.of("heuristic-v1","heuristic-v2").contains(result.method()))throw invalid();
            if(!result.level().equals(score>=60?"HIGH":score>=25?"REVIEW":"LIMITED_SIGNALS"))throw invalid();
        }
        // Preserve ordered detector evidence. Never combine unlike score semantics.
        return new ScanModels.Detection(score,result.level(),List.copyOf(result.evidence()),result.method());
    }
    private ScanModels.Detection validateCombined(String type,ScanModels.Detection result){
        if(result==null||result.score()!=null||result.riskReport()==null)throw invalid();
        var report=result.riskReport();
        try{
            if(!report.components().stream().map(RiskReport.Component::detector).toList().equals(RiskAggregationPolicy.detectors(type)))throw invalid();
            for(var c:report.components()){
                java.time.OffsetDateTime.parse(c.observedAt());
                if("UNAVAILABLE".equals(c.status())){
                    if(c.score()!=null||c.method()!=null||c.level()!=null||!"NONE".equals(c.scoreKind())||
                        c.errorCode()==null||!c.errorCode().matches("[A-Z0-9_]{1,64}")||!c.evidence().isEmpty())throw invalid();
                }else{
                    boolean abstained="INCONCLUSIVE".equals(c.status());
                    if(!abstained&&!"AVAILABLE".equals(c.status()))throw invalid();
                    if(c.errorCode()!=null||!java.util.Objects.equals(c.scoreKind(),abstained?"NONE":RiskAggregationPolicy.scoreKind(c.detector()))||
                        (abstained?c.score()!=null:c.score()==null)||abstained!="INCONCLUSIVE".equals(c.level()))throw invalid();
                    validate(c.detector(),new ScanModels.Detection(abstained?0:c.score(),c.level(),c.evidence(),c.method()));
                }
            }
            if(report.components().stream().allMatch(c->"UNAVAILABLE".equals(c.status())))throw invalid();
            var expected=RiskAggregationPolicy.combine(type,report.components());
            if(!expected.equals(report)||!expected.level().equals(result.level())||
                !expected.policyVersion().equals(result.method())||!RiskAggregationPolicy.flatten(expected).equals(result.evidence()))throw invalid();
            return result;
        }catch(IllegalArgumentException|NullPointerException|java.time.DateTimeException ex){throw invalid();}
    }
    private ApiException invalid(){return new ApiException(HttpStatus.BAD_GATEWAY,"INVALID_DETECTOR_RESPONSE");}
}
