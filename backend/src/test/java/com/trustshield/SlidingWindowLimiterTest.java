package com.trustshield;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SlidingWindowLimiterTest {
    @Test void rollingExpiryAndEviction(){
        AtomicLong clock=new AtomicLong();
        var limiter=new SlidingWindowLimiter(60,clock::get);
        assertTrue(limiter.admit("a",2,3));
        clock.set(59);
        assertTrue(limiter.admit("a",2,3));
        assertTrue(limiter.admit("b",2,3));
        clock.set(60);
        assertTrue(limiter.admit("c",2,3));
        assertFalse(limiter.admit("a",2,3));
        clock.set(119);
        assertTrue(limiter.admit("d",2,3));
        assertEquals(2,limiter.trackedAccounts());
    }
    @Test void concurrentAdmissionNeverExceedsCap(){
        var limiter=new SlidingWindowLimiter(60,()->0L);
        long accepted=IntStream.range(0,1000).parallel()
            .filter(i->limiter.admit("account-"+i,2,50)).count();
        assertEquals(50,accepted);
        assertEquals(50,limiter.trackedAccounts());
    }
}
