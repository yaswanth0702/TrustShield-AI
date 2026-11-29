package com.trustshield;
import java.util.List;

// Keep separate score semantics, evidence and provenance for each detector.
public record RiskReport(String policyVersion,String status,String level,boolean disagreement,
                         List<Component> components,List<String> guidance) {
    public record Component(String detector,String status,Integer score,String scoreKind,String level,
                            String method,String observedAt,String errorCode,List<String> evidence) {}
}
