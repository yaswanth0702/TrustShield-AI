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

    public record Assessment(String task,String status,String modelVersion,Double score) {}

    public record Report(String format,String method,String authenticity,String status,
                         Integer textCharacters,Boolean qrDetected,Boolean qrDecoded,
                         Integer width,Integer height,Integer pages,Integer pagesSampled,
                         Double durationSeconds,Double audioSampleSeconds,Double audioRms,Double audioClippedFraction,
                         Integer videoFramesSampled,List<String> evidence,List<String> limitations,List<Assessment> authenticityAssessments) {}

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
            return inspectBytes(data);
        }finally{slots.release();}
    }
    // Shared parser client for immediate inspection and the durable worker.
    public Report inspectBytes(byte[] data){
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
    }
    static boolean valid(Report r){
        return r!=null&&r.format()!=null&&Set.of("PDF","PNG","JPEG","WAV","MP3","MP4").contains(r.format())
            &&"media-inspection-v1".equals(r.method())&&"NOT_ASSESSED".equals(r.authenticity())
            &&r.status()!=null&&Set.of("REVIEW","LIMITED_INSPECTION").contains(r.status())
            &&r.textCharacters()!=null&&r.textCharacters()>=0&&r.textCharacters()<=40000
            &&r.qrDetected()!=null&&r.qrDecoded()!=null&&(!r.qrDecoded()||r.qrDetected())
            &&assessmentsValid(r)
            &&bounded(r.evidence())&&bounded(r.limitations())&&!r.limitations().isEmpty()
            &&(r.evidence().isEmpty()?"LIMITED_INSPECTION":"REVIEW").equals(r.status());
    }
    private static boolean assessmentsValid(Report r){
        if(r.authenticityAssessments()==null||r.authenticityAssessments().size()>4)return false;
        var tasks=new java.util.HashSet<String>();
        for(var a:r.authenticityAssessments()){
            if(a==null||a.task()==null||!tasks.add(a.task())||a.status()==null)return false;
            boolean appropriate=switch(a.task()){
                case "image_generated","face_manipulation" -> Set.of("PNG","JPEG").contains(r.format());
                case "synthetic_voice" -> Set.of("WAV","MP3","MP4").contains(r.format())&&r.audioSampleSeconds()!=null;
                case "video_manipulation" -> "MP4".equals(r.format())&&r.videoFramesSampled()!=null;
                default -> false;
            };
            if(!appropriate||!Set.of("MODEL_NOT_ACTIVE","UNAVAILABLE","INCONCLUSIVE","MANIPULATION_SIGNALS","LIMITED_SIGNALS").contains(a.status()))return false;
            if(a.modelVersion()!=null&&!a.modelVersion().matches("[a-f0-9]{64}"))return false;
            if(a.score()!=null&&(!Double.isFinite(a.score())||a.score()<0||a.score()>1||a.modelVersion()==null))return false;
            if("MODEL_NOT_ACTIVE".equals(a.status())&&(a.score()!=null||a.modelVersion()!=null))return false;
            if("UNAVAILABLE".equals(a.status())&&a.score()!=null)return false;
            if(Set.of("MANIPULATION_SIGNALS","LIMITED_SIGNALS").contains(a.status())&&a.score()==null)return false;
        }
        return true;
    }
    private static boolean bounded(List<String> items){
        return items!=null&&items.size()<=20&&items.stream().allMatch(s->s!=null&&s.length()<=400);
    }
}
