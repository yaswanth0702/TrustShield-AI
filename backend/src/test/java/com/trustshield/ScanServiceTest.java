package com.trustshield;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class ScanServiceTest {
    private final ScanStore store=mock(ScanStore.class);
    private final DetectorStrategy detector=mock(DetectorStrategy.class);
    private final UUID owner=UUID.randomUUID();
    private final String key="fixture-idempotency-key";
    private final ScanModels.Request request=new ScanModels.Request("TEXT","act now");
    private final IdempotencyFingerprint fingerprints=new IdempotencyFingerprint("ab".repeat(32));
    private ScanService service(){
        when(detector.type()).thenReturn("TEXT");
        return new ScanService(store,fingerprints,new DetectorRegistry(List.of(detector)),new RiskAssessmentService());
    }
    @Test void replaySkipsDetector(){
        var service=service();
        var result=new ScanModels.Result(UUID.randomUUID(),"TEXT",15,"LIMITED_SIGNALS",List.of("Urgent language"),"heuristic-v1",OffsetDateTime.now());
        when(store.replay(owner,key,fingerprints.digest("TEXT","act now"))).thenReturn(Optional.of(result));
        assertSame(result,service.scan(owner,request,key));
        verify(detector,never()).analyze(any());
        verify(store,never()).save(any(),any(),any(),any(),any());
    }
    @Test void invalidDetectorResponseIsNotStored(){
        var service=service();
        when(store.replay(any(),any(),any())).thenReturn(Optional.empty());
        when(detector.analyze(request)).thenReturn(new ScanModels.Detection(100,"LIMITED_SIGNALS",List.of(),"heuristic-v1"));
        assertEquals("INVALID_DETECTOR_RESPONSE",assertThrows(ApiException.class,()->service.scan(owner,request,key)).code());
        verify(store,never()).save(any(),any(),any(),any(),any());
    }
    @Test void successfulScanPersistsForOwner(){
        var service=service();
        var detection=new ScanModels.Detection(15,"LIMITED_SIGNALS",List.of("Urgent language"),"heuristic-v1");
        when(store.replay(any(),any(),any())).thenReturn(Optional.empty());
        when(detector.analyze(request)).thenReturn(detection);
        service.scan(owner,request,key);
        verify(store).save(owner,"TEXT",detection,key,fingerprints.digest("TEXT","act now"));
    }
}
