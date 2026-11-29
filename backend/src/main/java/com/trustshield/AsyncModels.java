package com.trustshield;
import java.time.OffsetDateTime;
import java.util.UUID;
public final class AsyncModels {
    private AsyncModels(){}
    public record Status(UUID id,String type,String state,int attempts,int priority,
                         String errorCode,OffsetDateTime createdAt,OffsetDateTime deadlineAt) {
        public boolean terminal(){return switch(state){case "COMPLETED","FAILED","EXPIRED","CANCELLED"->true;default->false;};}
    }
    record Claim(UUID id,UUID owner,String kind,byte[] ciphertext,UUID lease,int attempts){}
    record Event(UUID id,String type){}
}
