package com.trustshield;
import java.util.UUID;
import java.util.concurrent.*;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.*;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.KafkaTemplate;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.scheduling.annotation.*;
import org.springframework.stereotype.Component;
import jakarta.annotation.PreDestroy;

@Configuration
@EnableScheduling
@ConditionalOnProperty(name="trustshield.worker.enabled",havingValue="true")
class AsyncWorkerConfiguration {
    @Bean NewTopic asyncScansTopic(){return TopicBuilder.name("trustshield.scan.request.v1").partitions(3).replicas(1).build();}
    @Bean NewTopic asyncDeadTopic(){return TopicBuilder.name("trustshield.scan.dead.v1").partitions(1).replicas(1).build();}
}
@Component
@ConditionalOnProperty(name="trustshield.worker.enabled",havingValue="true")
public class AsyncWorker {
    private static final Logger log=LoggerFactory.getLogger(AsyncWorker.class);
    private final AsyncJobRepository jobs;
    private final AsyncCipher cipher;
    private final DetectorRegistry detectors;
    private final RiskAssessmentService risk;
    private final KafkaTemplate<String,String> kafka;
    private final ExecutorService workers=Executors.newFixedThreadPool(2);
    private final Semaphore slots=new Semaphore(2);
    public AsyncWorker(AsyncJobRepository jobs,AsyncCipher cipher,DetectorRegistry detectors,RiskAssessmentService risk,KafkaTemplate<String,String> kafka){
        this.jobs=jobs;this.cipher=cipher;this.detectors=detectors;this.risk=risk;this.kafka=kafka;
    }
    @Scheduled(fixedDelay=250)
    public void publish(){
        var event=jobs.nextEvent();
        if(event.isEmpty())return;
        var e=event.get();
        try{
            boolean dead="ASYNC_FAILED".equals(e.type());
            kafka.send(dead?"trustshield.scan.dead.v1":"trustshield.scan.request.v1",e.id().toString(),e.id().toString()).get(5,TimeUnit.SECONDS);
            if(dead)jobs.markDeadLetterSent(e.id());
        }catch(InterruptedException ex){Thread.currentThread().interrupt();}
        catch(Exception ex){log.warn("Async outbox delivery deferred");}
    }
    @KafkaListener(topics="trustshield.scan.request.v1",groupId="trustshield-dispatch-v1")
    public void dispatch(String event){
        UUID id;
        try{id=UUID.fromString(event);}catch(IllegalArgumentException ex){return;}
        jobs.acceptEvent(id); // DB commit precedes Kafka offset commit; duplicates are harmless.
    }
    @Scheduled(fixedDelay=250)
    public void work(){
        while(slots.tryAcquire()){
            try{
                var claim=jobs.claim();
                if(claim.isEmpty()){slots.release();return;}
                workers.submit(()->{try{process(claim.get());}finally{slots.release();}});
            }catch(RuntimeException ex){slots.release();throw ex;}
        }
    }
    private void process(AsyncModels.Claim c){
        try{
            String content=cipher.decrypt(c.id(),c.owner(),c.kind(),c.ciphertext());
            var request=new ScanModels.Request(c.kind(),content);
            var result=risk.validate(c.kind(),detectors.resolve(c.kind()).analyze(request));
            jobs.complete(c,result);
        }catch(ApiException ex){
            jobs.fail(c,ex.code(),ex.status().is5xxServerError());
        }catch(IllegalArgumentException ex){jobs.fail(c,"INPUT_UNAVAILABLE",false);}
        catch(RuntimeException ex){log.warn("Async execution deferred to lease recovery");}
    }
    @Scheduled(fixedDelay=2000)
    public void recover(){jobs.recover();}
    @PreDestroy public void stop(){workers.shutdownNow();}
}
