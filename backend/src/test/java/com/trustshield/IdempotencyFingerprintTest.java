package com.trustshield;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class IdempotencyFingerprintTest {
    @Test void deterministicAndScopedToTypeAndExactContent() {
        var f = new IdempotencyFingerprint("ab".repeat(32));
        String hash = f.digest("TEXT","hello");
        assertEquals(64, hash.length());
        assertTrue(IdempotencyFingerprint.matches(hash, f.digest("TEXT","hello")));
        assertFalse(IdempotencyFingerprint.matches(hash, f.digest("SMS","hello")));
        assertFalse(IdempotencyFingerprint.matches(hash, f.digest("TEXT","hello ")));
        assertFalse(IdempotencyFingerprint.matches(hash, new IdempotencyFingerprint("cd".repeat(32)).digest("TEXT","hello")));
    }
    @Test void rejectsInvalidSecret() {
        assertThrows(IllegalArgumentException.class, () -> new IdempotencyFingerprint("short"));
    }
}
