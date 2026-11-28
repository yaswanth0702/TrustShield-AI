package com.trustshield;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DetectorCircuitBreakerTest {
    @Test void opensAndAllowsExactlyOneProbeWithLateCompletionFencing(){
        var now=new AtomicLong();
        var circuit=new DetectorCircuitBreaker(2,Duration.ofSeconds(15),now::get);
        var late=circuit.acquire().orElseThrow();
        circuit.failure(circuit.acquire().orElseThrow());
        circuit.failure(circuit.acquire().orElseThrow());
        circuit.success(late);
        assertEquals(DetectorCircuitBreaker.State.OPEN,circuit.state());
        assertTrue(circuit.acquire().isEmpty());
        now.addAndGet(Duration.ofSeconds(15).toNanos());
        var probe=circuit.acquire().orElseThrow();
        assertTrue(probe.probe());
        assertTrue(circuit.acquire().isEmpty());
        circuit.failure(probe);
        assertEquals(DetectorCircuitBreaker.State.OPEN,circuit.state());
        now.addAndGet(Duration.ofSeconds(15).toNanos());
        circuit.success(circuit.acquire().orElseThrow());
        assertEquals(DetectorCircuitBreaker.State.CLOSED,circuit.state());
    }
    @Test void successfulRequestResetsFailureCount(){
        var circuit=new DetectorCircuitBreaker(2,Duration.ofSeconds(1),System::nanoTime);
        circuit.failure(circuit.acquire().orElseThrow());
        circuit.success(circuit.acquire().orElseThrow());
        circuit.failure(circuit.acquire().orElseThrow());
        assertEquals(DetectorCircuitBreaker.State.CLOSED,circuit.state());
    }
}
