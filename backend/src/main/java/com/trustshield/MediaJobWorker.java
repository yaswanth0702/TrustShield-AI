package com.trustshield;
import java.util.*;
import java.util.concurrent.*;
import jakarta.annotation.PreDestroy;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.*;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.slf4j.*;

@Configuration
@ConditionalOnProperty(name="trustshield.worker.enabled",havingValue="true")
class MediaTopicConfiguration{
    @Bean NewTopic mediaTopic(){return TopicBuilder.name("trustshield.media.request.v1").partitions(1).replicas(1).build();}
}
@Component
@ConditionalOnProperty(name="trustshield.worker.enabled",havingValue="true")
public class MediaJobWorker {
    private static final Logger log=LoggerFactory.getLogger(MediaJobWorker.class);
    private final MediaJobs jobs;private final AsyncCipher cipher;private final MediaController media;private final KafkaTemplate<String,String> kafka;
    private final ExecutorService executor=Executors.newSingleThreadExecutor();
    private final Semaphore slot=new Semaphore(1);
    public MediaJobWorker(MediaJobs jobs,AsyncCipher cipher,MediaController media,KafkaTemplate<String,String> kafka){
        this.jobs=jobs;this.cipher=cipher;this.media=media;this.kafka=kafka;
    }
    @Scheduled(fixedDelay=500)
    public void publish(){
        var id=jobs.nextEvent();if(id.isEmpty())return;
        try{kafka.send("trustshield.media.request.v1",id.get().toString(),id.get().toString()).get(5,TimeUnit.SECONDS);}
        catch(InterruptedException e){Thread.currentThread().interrupt();}
        catch(Exception e){log.warn("Media event delivery deferred");}
    }
    @KafkaListener(topics="trustshield.media.request.v1",groupId="trustshield-media-v1")
    public void consume(String message){
        UUID id;try{id=UUID.fromString(message);}catch(IllegalArgumentException e){return;}
        jobs.accept(id);
    }
    @Scheduled(fixedDelay=500)
    public void work(){
        if(!slot.tryAcquire())return;
        try{
            var c=jobs.claim();
            if(c.isEmpty()){slot.release();return;}
            executor.submit(()->{try{process(c.get());}finally{slot.release();}});
        }catch(RuntimeException e){slot.release();throw e;}
    }
    private void process(MediaJobs.Claim c){
        byte[] data=null;
        try{
            data=cipher.decryptBytes(c.id(),c.owner(),"MEDIA",c.ciphertext());
            jobs.complete(c,media.inspectBytes(data));
        }catch(ApiException e){jobs.fail(c,e.code(),e.status().is5xxServerError());}
        catch(IllegalArgumentException e){jobs.fail(c,"INPUT_UNAVAILABLE",false);}
        catch(RuntimeException e){log.warn("Media execution deferred to lease recovery");}
        finally{if(data!=null)Arrays.fill(data,(byte)0);}
    }
    @PreDestroy public void shutdown(){executor.shutdownNow();}
}
