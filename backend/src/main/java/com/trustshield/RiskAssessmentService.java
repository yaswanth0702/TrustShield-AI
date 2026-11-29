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
        if(result==null||result.score()==null||result.score()<0||result.score()>100||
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
    private ApiException invalid(){return new ApiException(HttpStatus.BAD_GATEWAY,"INVALID_DETECTOR_RESPONSE");}
}
