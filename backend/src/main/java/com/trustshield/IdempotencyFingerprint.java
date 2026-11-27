package com.trustshield;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class IdempotencyFingerprint {
    private final byte[] secret;

    public IdempotencyFingerprint(@Value("${SCAN_HMAC_SECRET}") String secret) {
        if (secret == null || !secret.matches("[0-9a-fA-F]{64}"))
            throw new IllegalArgumentException("SCAN_HMAC_SECRET must contain 64 hexadecimal characters");
        this.secret = HexFormat.of().parseHex(secret);
    }

    public String digest(String type, String content) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            mac.update(type.getBytes(StandardCharsets.UTF_8));
            mac.update((byte) 0);
            return HexFormat.of().formatHex(mac.doFinal(content.getBytes(StandardCharsets.UTF_8)));
        } catch (java.security.GeneralSecurityException e) {
            throw new IllegalStateException("Fingerprint unavailable", e);
        }
    }

    static boolean matches(String first, String second) {
        return first != null && second != null && MessageDigest.isEqual(
            first.getBytes(StandardCharsets.US_ASCII), second.getBytes(StandardCharsets.US_ASCII));
    }
}
