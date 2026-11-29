package com.trustshield;
import jakarta.validation.Valid;
import java.util.List;
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.HttpStatus;

@RestController
@RequestMapping("/api/jobs")
public class AsyncScanController {
    private final AsyncJobRepository jobs;
    private final AsyncCipher cipher;
    private final AsyncRedis redis;
    private final IdempotencyFingerprint fingerprints;
    public AsyncScanController(AsyncJobRepository jobs,AsyncCipher cipher,AsyncRedis redis,IdempotencyFingerprint fingerprints){
        this.jobs=jobs;this.cipher=cipher;this.redis=redis;this.fingerprints=fingerprints;
    }
    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    public AsyncModels.Status submit(@AuthenticationPrincipal Jwt jwt,@Valid @RequestBody ScanModels.Request request,
         @RequestHeader(value="Idempotency-Key",required=false) String key,@RequestParam(defaultValue="5") int priority){
        if(priority<0||priority>10)throw new ApiException(HttpStatus.BAD_REQUEST,"INVALID_PRIORITY");
        if(key!=null&&!key.matches("[A-Za-z0-9._:-]{16,128}"))throw new ApiException(HttpStatus.BAD_REQUEST,"INVALID_IDEMPOTENCY_KEY");
        UUID owner=UUID.fromString(jwt.getSubject()),id=UUID.randomUUID();
        String effective=key==null?UUID.randomUUID().toString():key;
        String hash=fingerprints.digest(request.type(),request.content());
        var existing=jobs.replay(owner,effective,hash,priority);
        if(existing.isPresent())return existing.get();
        redis.admit(owner);
        return jobs.submit(id,owner,request.type(),effective,hash,priority,cipher.encrypt(id,owner,request.type(),request.content()));
    }
    @GetMapping("/{id}")
    public AsyncModels.Status get(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id){
        UUID owner=UUID.fromString(jwt.getSubject());
        return redis.get(owner,id).orElseGet(()->{
            var result=jobs.get(owner,id).orElseThrow(()->new ApiException(HttpStatus.NOT_FOUND,"JOB_NOT_FOUND"));
            redis.cache(owner,result);return result;
        });
    }
    @GetMapping
    public List<AsyncModels.Status> list(@AuthenticationPrincipal Jwt jwt){return jobs.list(UUID.fromString(jwt.getSubject()));}
}
