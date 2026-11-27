package com.trustshield;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static com.trustshield.ScanStateRepository.State.*;

class ScanStateRepositoryTest {
    @Test void transitionRules() {
        assertTrue(ScanStateRepository.allowed(QUEUED,RUNNING));
        assertTrue(ScanStateRepository.allowed(RUNNING,COMPLETED));
        assertTrue(ScanStateRepository.allowed(RUNNING,QUEUED));
        assertFalse(ScanStateRepository.allowed(QUEUED,COMPLETED));
        assertFalse(ScanStateRepository.allowed(COMPLETED,RUNNING));
        assertFalse(ScanStateRepository.allowed(CANCELLED,QUEUED));
    }
}
