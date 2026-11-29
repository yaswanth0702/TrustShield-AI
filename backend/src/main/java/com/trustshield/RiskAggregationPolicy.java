package com.trustshield;
import java.util.List;
import java.util.ArrayList;
import java.util.LinkedHashSet;

public final class RiskAggregationPolicy {
    public static final String VERSION="risk-aggregation-v1";
    private RiskAggregationPolicy(){}
    public static boolean combined(String type){return "SMS_RISK".equals(type)||"URL_RISK".equals(type);}
    public static List<String> detectors(String type){
        return switch(type){
            case "SMS_RISK" -> List.of("TEXT","SMS");
            case "URL_RISK" -> List.of("URL","URL_ML");
            default -> throw new IllegalArgumentException("Unsupported combined scan");
        };
    }
    public static String scoreKind(String type){
        return switch(type){
            case "SMS" -> "SPAM_MODEL_UNCALIBRATED";
            case "URL_ML" -> "PHISHING_MODEL_UNCALIBRATED";
            case "TEXT","URL" -> "HEURISTIC";
            default -> throw new IllegalArgumentException("Unsupported detector");
        };
    }
    private static boolean strong(RiskReport.Component c){
        return List.of("HIGH","SPAM_SIGNALS","PHISHING_SIGNALS").contains(c.level());
    }
    private static boolean limited(RiskReport.Component c){
        return List.of("LIMITED_SIGNALS","LIMITED_SPAM_SIGNALS","LIMITED_PHISHING_SIGNALS").contains(c.level());
    }
    public static RiskReport combine(String type,List<RiskReport.Component> components){
        if(!components.stream().map(RiskReport.Component::detector).toList().equals(detectors(type)))
            throw new IllegalArgumentException("Wrong detector set or order");
        var usable=components.stream().filter(c->"AVAILABLE".equals(c.status())).toList();
        String status=usable.size()==components.size()?"AVAILABLE":usable.isEmpty()?"INCONCLUSIVE":"PARTIAL";
        boolean anyStrong=usable.stream().anyMatch(RiskAggregationPolicy::strong);
        boolean anyLimited=usable.stream().anyMatch(RiskAggregationPolicy::limited);
        boolean disagreement=anyStrong&&anyLimited;
        String level=usable.isEmpty()?"INCONCLUSIVE":anyStrong?"HIGH":
            !"AVAILABLE".equals(status)||usable.stream().anyMatch(c->"REVIEW".equals(c.level()))?"REVIEW":"LIMITED_SIGNALS";
        var guidance=new ArrayList<String>();
        guidance.add("No combined fraud probability is calculated. Each score has a different meaning.");
        if(disagreement)guidance.add("Detectors disagree; do not dismiss strong signals. Verify independently.");
        if("PARTIAL".equals(status))guidance.add("At least one detector could not assess this input. Missing evidence is not evidence of safety.");
        if("INCONCLUSIVE".equals(status))guidance.add("No detector produced an actionable score. No safety conclusion is possible.");
        if("SMS_RISK".equals(type))guidance.add("Spam classification is not fraud detection. Verify the sender through a known contact channel.");
        else guidance.add("Only URL text was examined. The destination was not visited or verified.");
        guidance.add("Do not send money or credentials until independently verified. Limited signals do not mean safe.");
        return new RiskReport(VERSION,status,level,disagreement,List.copyOf(components),List.copyOf(guidance));
    }
    public static List<String> flatten(RiskReport report){
        var evidence=new LinkedHashSet<String>();
        for(var component:report.components())evidence.addAll(component.evidence());
        return List.copyOf(evidence);
    }
}
