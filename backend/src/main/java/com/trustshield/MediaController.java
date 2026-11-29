package com.trustshield;

import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;
import java.util.Set;
import java.util.concurrent.Semaphore;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.*;

@RestController
@RequestMapping("/api/media")
public class MediaController {
    static final int MAX_BYTES=8*1024*1024;
    private final RestClient client;
    private final AuthRateLimiter limiter;
    private final Semaphore slots=new Semaphore(2);

    public record Report(String format,String method,String authenticity,String status,
                         Integer textCharacters,Boolean qrDetected,Boolean qrDecoded,
                         Integer width,Integer height,Integer pages,Integer pagesSampled,
                         Double durationSeconds,Double audioSampleSeconds,Double audioRms,Double audioClippedFraction,
                         Integer videoFramesSampled,List<String> evidence,List<String> limitations) {}

    public MediaController(@Value("${MEDIA_URL:http://media:8000}") String url,AuthRateLimiter limiter){
        var factory=new JdkClientHttpRequestFactory(HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2)).followRedirects(HttpClient.Redirect.NEVER).build());
        factory.setReadTimeout(Duration.ofSeconds(40));
        this.client=RestClient.builder().baseUrl(url).requestFactory(factory).build();
        this.limiter=limiter;
    }

    @PostMapping(value="/inspect",consumes=MediaType.APPLICATION_OCTET_STREAM_VALUE)
    public Report inspect(@AuthenticationPrincipal Jwt jwt,HttpServletRequest request){
        limiter.check("media-inspect",jwt.getSubject(),20,60);
        if(request.getContentLengthLong()>MAX_BYTES)throw new ApiException(HttpStatus.PAYLOAD_TOO_LARGE,"MEDIA_SIZE_LIMIT");
        if(!slots.tryAcquire())throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"MEDIA_BUSY");
        try{
            byte[] data;
            try{data=request.getInputStream().readNBytes(MAX_BYTES+1);}
            catch(IOException ex){throw new ApiException(HttpStatus.BAD_REQUEST,"INVALID_MEDIA_UPLOAD");}
            if(data.length==0)throw new ApiException(HttpStatus.BAD_REQUEST,"EMPTY_MEDIA");
            if(data.length>MAX_BYTES)throw new ApiException(HttpStatus.PAYLOAD_TOO_LARGE,"MEDIA_SIZE_LIMIT");
            try{
                var report=client.post().uri("/inspect").contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .body(data).retrieve().body(Report.class);
                if(!valid(report))throw new ApiException(HttpStatus.BAD_GATEWAY,"INVALID_MEDIA_RESPONSE");
                return report;
            }catch(RestClientResponseException ex){
                int status=ex.getStatusCode().value();
                if(status==400||status==415||status==422)throw new ApiException(HttpStatus.BAD_REQUEST,"UNREADABLE_MEDIA");
                if(status==413)throw new ApiException(HttpStatus.PAYLOAD_TOO_LARGE,"MEDIA_SIZE_LIMIT");
                if(status==408||status==503)throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"MEDIA_UNAVAILABLE");
                throw new ApiException(HttpStatus.BAD_GATEWAY,"INVALID_MEDIA_RESPONSE");
            }catch(ResourceAccessException ex){
                throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE,"MEDIA_UNAVAILABLE");
            }catch(RestClientException ex){
                throw new ApiException(HttpStatus.BAD_GATEWAY,"INVALID_MEDIA_RESPONSE");
            }
        }finally{slots.release();}
    }
    static boolean valid(Report r){
        return r!=null&&r.format()!=null&&Set.of("PDF","PNG","JPEG","WAV","MP3","MP4").contains(r.format())
            &&"media-inspection-v1".equals(r.method())&&"NOT_ASSESSED".equals(r.authenticity())
            &&r.status()!=null&&Set.of("REVIEW","LIMITED_INSPECTION").contains(r.status())
            &&r.textCharacters()!=null&&r.textCharacters()>=0&&r.textCharacters()<=40000
            &&r.qrDetected()!=null&&r.qrDecoded()!=null&&(!r.qrDecoded()||r.qrDetected())
            &&bounded(r.evidence())&&bounded(r.limitations())&&!r.limitations().isEmpty()
            &&(r.evidence().isEmpty()?"LIMITED_INSPECTION":"REVIEW").equals(r.status());
    }
    private static boolean bounded(List<String> items){
        return items!=null&&items.size()<=20&&items.stream().allMatch(s->s!=null&&s.length()<=400);
    }
}
