package com.trustshield;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;

class AuthRateLimiterTest {
    @Test void accountAndGlobalCapsReset() {
        AtomicLong time=new AtomicLong();
        var limiter=new AuthRateLimiter(time::get);
        limiter.check("login","a",2,3);
        limiter.check("login","a",2,3);
        assertThrows(ResponseStatusException.class,()->limiter.check("login","a",2,3));
        limiter.check("login","b",2,3);
        assertThrows(ResponseStatusException.class,()->limiter.check("login","c",2,3));
        time.set(60_000_000_000L);
        assertDoesNotThrow(()->limiter.check("login","a",2,3));
    }
    @Test void passwordByteLimit() {
        assertFalse(AuthService.validPassword("short"));
        assertFalse(AuthService.validPassword("😀".repeat(19)));
        assertTrue(AuthService.validPassword("a".repeat(72)));
        assertFalse(AuthService.validPassword("a".repeat(73)));
    }
}
