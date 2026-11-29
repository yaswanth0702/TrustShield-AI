package com.trustshield;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class RiskAggregationTest {
    private final PythonDetectorClient client=mock(PythonDetectorClient.class);
    private final RiskAssessmentService validator=new RiskAssessmentService();
    private final CombinedRiskDetector combined=new CombinedRiskDetector(client,validator);
    private final String text="fixture message";
    private final String url="https://example.invalid";
    private ScanModels.Detection run(String type,String input){
        return validator.validate(type,combined.analyze(new ScanModels.Request(type,input)));
    }
    @Test void disagreementDoesNotSuppressStrongSignals(){
        when(client.analyze(new ScanModels.Request("TEXT",text))).thenReturn(new ScanModels.Detection(70,"HIGH",List.of("a","a"),"heuristic-v2"));
        when(client.analyze(new ScanModels.Request("SMS",text))).thenReturn(new ScanModels.Detection(4,"LIMITED_SPAM_SIGNALS",List.of("b"),"sms-ml-"+"a".repeat(20)));
        var result=run("SMS_RISK",text);var report=result.riskReport();
        assertNull(result.score());assertEquals("AVAILABLE",report.status());assertEquals("HIGH",report.level());
        assertTrue(report.disagreement());assertEquals(List.of("a","b"),result.evidence());
        assertEquals("HEURISTIC",report.components().getFirst().scoreKind());
        assertEquals("SPAM_MODEL_UNCALIBRATED",report.components().getLast().scoreKind());
    }
    @Test void missingModelGivesPartialNotSafe(){
        when(client.analyze(new ScanModels.Request("URL",url))).thenReturn(new ScanModels.Detection(0,"LIMITED_SIGNALS",List.of(),"heuristic-v2"));
        when(client.analyze(new ScanModels.Request("URL_ML",url))).thenThrow(new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"MODEL_UNAVAILABLE"));
        var result=run("URL_RISK",url);assertEquals("PARTIAL",result.riskReport().status());
        assertEquals("REVIEW",result.level());assertNull(result.riskReport().components().getLast().score());
        assertEquals("MODEL_UNAVAILABLE",result.riskReport().components().getLast().errorCode());
    }
    @Test void abstentionWithNoOtherScoreIsInconclusive(){
        when(client.analyze(new ScanModels.Request("TEXT",text))).thenThrow(new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"DETECTOR_UNAVAILABLE"));
        when(client.analyze(new ScanModels.Request("SMS",text))).thenReturn(new ScanModels.Detection(0,"INCONCLUSIVE",List.of("Unknown vocabulary"),"sms-nb-v1"));
        var result=run("SMS_RISK",text);assertEquals("INCONCLUSIVE",result.level());
        assertEquals("INCONCLUSIVE",result.riskReport().status());assertNull(result.score());
    }
    @Test void totalOutageIsRetryable(){
        when(client.analyze(any())).thenThrow(new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"DETECTOR_UNAVAILABLE"));
        assertEquals("RISK_DETECTORS_UNAVAILABLE",assertThrows(ApiException.class,()->run("URL_RISK",url)).code());
    }
    @Test void invalidInputRejected(){
        when(client.analyze(any())).thenThrow(new ApiException(HttpStatus.BAD_REQUEST,"INVALID_SCAN_INPUT"));
        assertEquals(HttpStatus.BAD_REQUEST,assertThrows(ApiException.class,()->run("URL_RISK",url)).status());
    }
    @Test void malformedDetectorResponseNotCounted(){
        when(client.analyze(new ScanModels.Request("URL",url))).thenReturn(new ScanModels.Detection(100,"LIMITED_SIGNALS",List.of(),"heuristic-v2"));
        when(client.analyze(new ScanModels.Request("URL_ML",url))).thenReturn(new ScanModels.Detection(80,"PHISHING_SIGNALS",List.of("model signal"),"url-ml-"+"b".repeat(20)));
        var result=run("URL_RISK",url);
        assertEquals("PARTIAL",result.riskReport().status());assertEquals("HIGH",result.level());
        assertEquals("INVALID_DETECTOR_RESPONSE",result.riskReport().components().getFirst().errorCode());
        assertThrows(ApiException.class,()->validator.validate("URL_RISK",new ScanModels.Detection(99,result.level(),result.evidence(),result.method(),result.riskReport())));
    }
    @Test void bothLimitedStillNotSafe(){
        when(client.analyze(new ScanModels.Request("URL",url))).thenReturn(new ScanModels.Detection(0,"LIMITED_SIGNALS",List.of(),"heuristic-v2"));
        when(client.analyze(new ScanModels.Request("URL_ML",url))).thenReturn(new ScanModels.Detection(2,"LIMITED_PHISHING_SIGNALS",List.of(),"url-ml-"+"b".repeat(20)));
        var report=run("URL_RISK",url).riskReport();
        assertEquals("AVAILABLE",report.status());assertEquals("LIMITED_SIGNALS",report.level());
        assertTrue(report.guidance().stream().anyMatch(s->s.contains("do not mean safe")));
    }
}
