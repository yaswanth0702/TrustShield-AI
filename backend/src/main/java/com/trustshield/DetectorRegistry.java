package com.trustshield;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

@Component
public class DetectorRegistry {
    private final Map<String,DetectorStrategy> strategies;
    public DetectorRegistry(List<DetectorStrategy> detectors) {
        Map<String,DetectorStrategy> map=new HashMap<>();
        for(var detector:detectors)
            if(map.putIfAbsent(detector.type(),detector)!=null)
                throw new IllegalStateException("Duplicate detector type");
        strategies=Map.copyOf(map);
    }
    public DetectorStrategy resolve(String type) {
        var detector=strategies.get(type);
        if(detector==null)throw new ApiException(HttpStatus.BAD_REQUEST,"UNSUPPORTED_SCAN_TYPE");
        return detector;
    }
}
