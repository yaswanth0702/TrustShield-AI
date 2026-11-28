package com.trustshield;

import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;

@Service
public class ScanService {
    private final ScanStore store;
    private final IdempotencyFingerprint fingerprint;
    private final DetectorRegistry detectors;
    private final RiskAssessmentService risk;

    public ScanService(ScanStore store,IdempotencyFingerprint fingerprint,DetectorRegistry detectors,RiskAssessmentService risk) {
        this.store=store; this.fingerprint=fingerprint; this.detectors=detectors; this.risk=risk;
    }

    // Never hold a database transaction during network inference.
    public ScanModels.Result scan(UUID owner,ScanModels.Request request,String key) {
        if (key!=null && !key.matches("[A-Za-z0-9._:-]{16,128}"))
            throw new ApiException(HttpStatus.BAD_REQUEST,"INVALID_IDEMPOTENCY_KEY");
        String effectiveKey=key==null?UUID.randomUUID().toString():key;
        String hash=fingerprint.digest(request.type(),request.content());
        var previous=store.replay(owner,effectiveKey,hash);
        if(previous.isPresent())return previous.get();
        var strategy=detectors.resolve(request.type());
        var detection=risk.validate(request.type(),strategy.analyze(request));
        return store.save(owner,request.type(),detection,effectiveKey,hash);
    }
    public ScanModels.Result get(UUID owner,UUID id) {
        return store.findById(owner,id).orElseThrow(()->new ApiException(HttpStatus.NOT_FOUND,"SCAN_NOT_FOUND"));
    }
    public List<ScanModels.Result> history(UUID owner,int limit) {
        if(limit<1||limit>100)throw new ApiException(HttpStatus.BAD_REQUEST,"INVALID_LIMIT");
        return store.history(owner,limit);
    }
    public void delete(UUID owner,UUID id) {
        if(!store.delete(owner,id))throw new ApiException(HttpStatus.NOT_FOUND,"SCAN_NOT_FOUND");
    }
}
