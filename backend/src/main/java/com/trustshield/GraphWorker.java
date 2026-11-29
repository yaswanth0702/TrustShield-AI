package com.trustshield;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.admin.NewTopic;
import org.slf4j.*;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.*;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
@Configuration
@ConditionalOnProperty(name="trustshield.worker.enabled",havingValue="true")
class GraphTopicConfiguration{
    @Bean NewTopic graphTopic(){return TopicBuilder.name("trustshield.graph.review.v1").partitions(3).replicas(1).build();}
}
@Component
@ConditionalOnProperty(name="trustshield.worker.enabled",havingValue="true")
public class GraphWorker {
    private static final Logger log=LoggerFactory.getLogger(GraphWorker.class);
    private final GraphRepository repo;private final GraphProjection projection;private final KafkaTemplate<String,String> kafka;
    public GraphWorker(GraphRepository repo,GraphProjection projection,KafkaTemplate<String,String> kafka){this.repo=repo;this.projection=projection;this.kafka=kafka;}
    @Scheduled(fixedDelay=500)
    public void publish(){
        var event=repo.nextEvent();if(event.isEmpty())return;
        try{var e=event.get();kafka.send("trustshield.graph.review.v1",e.owner().toString(),e.id().toString()).get(5,TimeUnit.SECONDS);}
        catch(InterruptedException ex){Thread.currentThread().interrupt();}
        catch(Exception ex){log.warn("Graph delivery deferred");}
    }
    @KafkaListener(topics="trustshield.graph.review.v1",groupId="trustshield-graph-v1")
    public void consume(String message){
        UUID id;try{id=UUID.fromString(message);}catch(IllegalArgumentException ex){return;}
        var owner=repo.pendingOwner(id);if(owner.isEmpty())return;
        try{
            var snapshot=repo.snapshot(owner.get());
            projection.replace(owner.get(),snapshot);
            repo.complete(owner.get(),snapshot.revision());
        }catch(RuntimeException ex){
            // Outbox remains pending; publisher retries even if Kafka offset advances.
            log.warn("Graph projection deferred");
        }
    }
}
