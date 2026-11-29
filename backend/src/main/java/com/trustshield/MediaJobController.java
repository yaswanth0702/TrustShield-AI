package com.trustshield;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.Semaphore;
import org.springframework.http.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/media/jobs")
public class MediaJobController {
    private final MediaJobs jobs;private final AsyncCipher cipher;private final IdempotencyFingerprint hmac;private final AuthRateLimiter limiter;
    private final Semaphore slots=new Semaphore(2);
    public MediaJobController(MediaJobs jobs,AsyncCipher cipher,IdempotencyFingerprint hmac,AuthRateLimiter limiter){
        this.jobs=jobs;this.cipher=cipher;this.hmac=hmac;this.limiter=limiter;
    }
    private UUID owner(Jwt jwt){return UUID.fromString(jwt.getSubject());}
    @PostMapping(consumes=MediaType.APPLICATION_OCTET_STREAM_VALUE)
    @ResponseStatus(HttpStatus.ACCEPTED)
    public MediaJobs.Status submit(@AuthenticationPrincipal Jwt jwt,@RequestHeader("Idempotency-Key") UUID key,HttpServletRequest request){
        UUID owner=owner(jwt);limiter.check("media-job-write",owner.toString(),20,60);
        if(request.getContentLengthLong()>MediaController.MAX_BYTES)throw new ApiException(HttpStatus.PAYLOAD_TOO_LARGE,"MEDIA_SIZE_LIMIT");
        if(!slots.tryAcquire())throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"MEDIA_BUSY");
        byte[] data=null;
        try{
            try{data=request.getInputStream().readNBytes(MediaController.MAX_BYTES+1);}
            catch(IOException e){throw new ApiException(HttpStatus.BAD_REQUEST,"INVALID_MEDIA_UPLOAD");}
            if(data.length==0)throw new ApiException(HttpStatus.BAD_REQUEST,"EMPTY_MEDIA");
            if(data.length>MediaController.MAX_BYTES)throw new ApiException(HttpStatus.PAYLOAD_TOO_LARGE,"MEDIA_SIZE_LIMIT");
            UUID id=UUID.randomUUID();
            String hash=hmac.digest("media-job-v1:"+owner,HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(data)));
            return jobs.submit(id,owner,key,hash,cipher.encryptBytes(id,owner,"MEDIA",data));
        }catch(java.security.NoSuchAlgorithmException e){throw new IllegalStateException("Hash unavailable");}
        finally{if(data!=null)Arrays.fill(data,(byte)0);slots.release();}
    }
    @GetMapping public List<MediaJobs.Status> list(@AuthenticationPrincipal Jwt jwt){
        limiter.check("media-job-read",jwt.getSubject(),60,300);return jobs.list(owner(jwt));
    }
    @GetMapping("/{id}") public MediaJobs.Status get(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id){
        limiter.check("media-job-read",jwt.getSubject(),60,300);return jobs.get(owner(jwt),id);
    }
    @DeleteMapping("/{id}") @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id){
        limiter.check("media-job-write",jwt.getSubject(),20,60);jobs.delete(owner(jwt),id);
    }
}
