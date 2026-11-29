package com.trustshield;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.Semaphore;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.*;

@Component
public class PythonDetectorClient {
    private final RestClient client;
    private final Semaphore slots=new Semaphore(16);
    private final MeterRegistry metrics;
    private final Map<String,DetectorCircuitBreaker> circuits;

    @org.springframework.beans.factory.annotation.Autowired
    public PythonDetectorClient(@Value("${DETECTOR_URL:http://localhost:8000}") String url,MeterRegistry metrics) {
        this(buildClient(url),metrics);
    }
    PythonDetectorClient(RestClient client,MeterRegistry metrics) {
        this.client=client;this.metrics=metrics;
        circuits=Map.of("TEXT",newCircuit(),"URL",newCircuit(),"SMS",newCircuit(),"URL_ML",newCircuit());
    }
    private static DetectorCircuitBreaker newCircuit(){
        return new DetectorCircuitBreaker(3,Duration.ofSeconds(15),System::nanoTime);
    }
    private static RestClient buildClient(String url){
        var factory=new JdkClientHttpRequestFactory(HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(1)).build());
        factory.setReadTimeout(Duration.ofSeconds(3));
        return RestClient.builder().baseUrl(url).requestFactory(factory).build();
    }

    public ScanModels.Detection analyze(ScanModels.Request request){
        String type=request.type();
        var circuit=circuits.get(type);
        if(circuit==null)throw new ApiException(HttpStatus.BAD_REQUEST,"UNSUPPORTED_SCAN_TYPE");
        if(!slots.tryAcquire())throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"DETECTOR_BUSY");
        try {
            var permit=circuit.acquire().orElseThrow(()->new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"DETECTOR_CIRCUIT_OPEN"));
            try{
                // At most two attempts; inference is side-effect free. No retries for validation or missing model.
                var answer=attempt(request);
                circuit.success(permit);
                metrics.counter("trustshield.detector.requests","type",type,"outcome","success").increment();
                return answer;
            }catch(ApiException ex){
                if(ex.status()==HttpStatus.BAD_REQUEST || "MODEL_UNAVAILABLE".equals(ex.code()))circuit.success(permit);
                else circuit.failure(permit);
                metrics.counter("trustshield.detector.requests","type",type,"outcome",ex.code()).increment();
                throw ex;
            }catch(RuntimeException ex){
                circuit.failure(permit);
                throw new ApiException(HttpStatus.BAD_GATEWAY,"INVALID_DETECTOR_RESPONSE");
            }
        }finally{slots.release();}
    }

    private ScanModels.Detection attempt(ScanModels.Request request){
        for(int i=0;i<2;i++){
            try{
                var result=client.post().uri("/analyze").body(request).retrieve().body(ScanModels.Detection.class);
                if(result==null)throw new ApiException(HttpStatus.BAD_GATEWAY,"INVALID_DETECTOR_RESPONSE");
                return result;
            }catch(RestClientResponseException ex){
                int status=ex.getStatusCode().value();
                if(status==422)throw new ApiException(HttpStatus.BAD_REQUEST,"INVALID_SCAN_INPUT");
                if(status==503&&Set.of("SMS","URL_ML").contains(request.type()))throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"MODEL_UNAVAILABLE");
                if(status!=502&&status!=503&&status!=504)
                    throw new ApiException(HttpStatus.BAD_GATEWAY,"DETECTOR_RESPONSE_ERROR");
                if(i==1)throw unavailable();
            }catch(ResourceAccessException ex){
                if(i==1)throw unavailable();
            }catch(RestClientException ex){
                throw new ApiException(HttpStatus.BAD_GATEWAY,"INVALID_DETECTOR_RESPONSE");
            }
            metrics.counter("trustshield.detector.retries","type",request.type()).increment();
            try{Thread.sleep(100);}catch(InterruptedException ex){
                Thread.currentThread().interrupt();throw unavailable();
            }
        }
        throw unavailable();
    }
    private ApiException unavailable(){return new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"DETECTOR_UNAVAILABLE");}
}
