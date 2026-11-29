package com.trustshield;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Component;
import org.springframework.http.HttpStatus;

@Component
public class AsyncRedis {
    private final StringRedisTemplate redis;
    private final ObjectMapper json;
    public AsyncRedis(StringRedisTemplate redis,ObjectMapper json){this.redis=redis;this.json=json;}
    // Redis TIME prevents disagreement between application instance clocks.
    private static final DefaultRedisScript<Long> QUOTA=new DefaultRedisScript<>("""
        local t=redis.call('TIME')
        local now=t[1]*1000+math.floor(t[2]/1000)
        for _,k in ipairs(KEYS) do redis.call('ZREMRANGEBYSCORE',k,'-inf',now-60000) end
        if redis.call('ZCARD',KEYS[1])>=120 or redis.call('ZCARD',KEYS[2])>=20 then return 0 end
        for _,k in ipairs(KEYS) do redis.call('ZADD',k,now,ARGV[1]);redis.call('PEXPIRE',k,61000) end
        return 1
        """,Long.class);
    public void admit(UUID owner){
        Long accepted;
        try{accepted=redis.execute(QUOTA,List.of("ts:async:{quota}:global","ts:async:{quota}:"+owner),UUID.randomUUID().toString());}
        catch(RuntimeException ex){throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"QUOTA_UNAVAILABLE");}
        if(accepted==null)throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"QUOTA_UNAVAILABLE");
        if(accepted!=1)throw new ApiException(HttpStatus.TOO_MANY_REQUESTS,"ASYNC_RATE_LIMIT");
    }
    private String key(UUID owner,UUID id){return "ts:async:status:"+owner+":"+id;}
    public Optional<AsyncModels.Status> get(UUID owner,UUID id){
        try{
            String cached=redis.opsForValue().get(key(owner,id));
            if(cached==null)return Optional.empty();
            var value=json.readValue(cached,AsyncModels.Status.class);
            return value.id().equals(id)&&value.terminal()?Optional.of(value):Optional.empty();
        }catch(Exception ex){return Optional.empty();}
    }
    public void cache(UUID owner,AsyncModels.Status status){
        if(!status.terminal())return;
        try{redis.opsForValue().set(key(owner,status.id()),json.writeValueAsString(status),Duration.ofSeconds(30));}
        catch(Exception ex){/* PostgreSQL remains authoritative. */}
    }
}
