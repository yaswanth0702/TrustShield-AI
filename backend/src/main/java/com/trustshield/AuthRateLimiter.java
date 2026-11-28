package com.trustshield;

import java.util.HashMap;
import java.util.Map;
import java.util.function.LongSupplier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class AuthRateLimiter {
    private final LongSupplier clock;
    private long windowStart;
    private final Map<String,Integer> counts = new HashMap<>();

    public AuthRateLimiter() { this(System::nanoTime); }
    AuthRateLimiter(LongSupplier clock) {
        this.clock = clock;
        windowStart = clock.getAsLong();
    }

    // Local, single-instance fixed window. A global cap bounds memory and BCrypt work.
    public synchronized void check(String operation, String account, int perAccount, int global) {
        long now = clock.getAsLong();
        if (now - windowStart >= 60_000_000_000L) {
            counts.clear();
            windowStart = now;
        }
        String total = operation + ":all";
        String key = operation + ":account:" + account;
        if (counts.getOrDefault(total,0) >= global || counts.getOrDefault(key,0) >= perAccount)
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Try again later");
        counts.merge(total,1,Integer::sum);
        counts.merge(key,1,Integer::sum);
    }
}
