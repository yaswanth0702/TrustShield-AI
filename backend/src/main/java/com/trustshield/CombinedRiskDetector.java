package com.trustshield;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

@Service
public class CombinedRiskDetector {
    private final PythonDetectorClient client;
    private final RiskAssessmentService validator;
    public CombinedRiskDetector(PythonDetectorClient client,RiskAssessmentService validator){
        this.client=client;this.validator=validator;
    }
    public ScanModels.Detection analyze(ScanModels.Request request){
        var components=new ArrayList<RiskReport.Component>();
        for(String detector:RiskAggregationPolicy.detectors(request.type())){
            try{
                var result=validator.validate(detector,client.analyze(new ScanModels.Request(detector,request.content())));
                boolean abstained="INCONCLUSIVE".equals(result.level());
                components.add(new RiskReport.Component(detector,abstained?"INCONCLUSIVE":"AVAILABLE",
                    abstained?null:result.score(),abstained?"NONE":RiskAggregationPolicy.scoreKind(detector),
                    result.level(),result.method(),now(),null,List.copyOf(new LinkedHashSet<>(result.evidence()))));
            }catch(ApiException ex){
                if(!ex.status().is5xxServerError())throw ex;
                components.add(new RiskReport.Component(detector,"UNAVAILABLE",null,"NONE",null,null,now(),
                    ex.code(),List.of()));
            }
        }
        if(components.stream().allMatch(c->"UNAVAILABLE".equals(c.status())))
            throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"RISK_DETECTORS_UNAVAILABLE");
        var report=RiskAggregationPolicy.combine(request.type(),components);
        return new ScanModels.Detection(null,report.level(),RiskAggregationPolicy.flatten(report),report.policyVersion(),report);
    }
    private static String now(){return OffsetDateTime.now(ZoneOffset.UTC).toString();}
}
