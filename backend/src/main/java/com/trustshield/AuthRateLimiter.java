package com.trustshield;

import java.util.Map;
import java.util.function.LongSupplier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class AuthRateLimiter {
    private final Map<String,SlidingWindowLimiter> windows;
    public AuthRateLimiter(){this(System::nanoTime);}
    AuthRateLimiter(LongSupplier clock){
        windows=Map.of("login",new SlidingWindowLimiter(60_000_000_000L,clock),
            "register",new SlidingWindowLimiter(60_000_000_000L,clock),
            "refresh",new SlidingWindowLimiter(60_000_000_000L,clock),
            "code",new SlidingWindowLimiter(60_000_000_000L,clock),
            "consume",new SlidingWindowLimiter(60_000_000_000L,clock),
            "graph-write",new SlidingWindowLimiter(60_000_000_000L,clock),
            "graph-read",new SlidingWindowLimiter(60_000_000_000L,clock),
            "media-inspect",new SlidingWindowLimiter(60_000_000_000L,clock),
            "media-job-write",new SlidingWindowLimiter(60_000_000_000L,clock),
            "media-job-read",new SlidingWindowLimiter(60_000_000_000L,clock));
    }
    public void check(String operation,String account,int perAccount,int global){
        var window=windows.get(operation);
        if(window==null)throw new IllegalArgumentException("Unknown operation");
        if(!window.admit(account,perAccount,global))
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,"Try again later");
    }
}
