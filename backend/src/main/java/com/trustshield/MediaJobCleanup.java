package com.trustshield;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
// Cleanup runs in the API process even when Kafka or the worker is offline.
@Component
@EnableScheduling
@ConditionalOnProperty(name="trustshield.worker.enabled",havingValue="false",matchIfMissing=true)
public class MediaJobCleanup {
    private final MediaJobs jobs;
    public MediaJobCleanup(MediaJobs jobs){this.jobs=jobs;}
    @Scheduled(fixedDelay=2000) public void recover(){jobs.recover();}
}
