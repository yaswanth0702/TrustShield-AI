package com.trustshield;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AuthService {
    private final AuthRepository repository;
    private final PasswordEncoder passwords;
    private final JwtEncoder encoder;
    private final AuthRateLimiter limiter;
    private final SecureRandom random=new SecureRandom();
    private final String dummyHash;

    public AuthService(AuthRepository repository,PasswordEncoder passwords,JwtEncoder encoder,AuthRateLimiter limiter) {
        this.repository=repository; this.passwords=passwords; this.encoder=encoder; this.limiter=limiter;
        dummyHash=passwords.encode(UUID.randomUUID().toString());
    }

    record Tokens(String accessToken,String refreshToken,String tokenType,long expiresIn) {}

    static String normalizeEmail(String email) { return email.strip().toLowerCase(Locale.ROOT); }
    static boolean validPassword(String password) {
        return password != null && password.codePointCount(0,password.length())>=12
            && password.getBytes(StandardCharsets.UTF_8).length<=72 && password.indexOf(0)<0;
    }

    public void register(String email,String password) {
        String normalized=normalizeEmail(email);
        limiter.check("register",normalized,5,60);
        if (!validPassword(password) || normalized.length()>320)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Password must be at least 12 characters and at most 72 UTF-8 bytes");
        if (!repository.register(UUID.randomUUID(),normalized,passwords.encode(password)))
            throw new ResponseStatusException(HttpStatus.CONFLICT,"Account cannot be registered");
    }

    public Tokens login(String email,String password) {
        String normalized=normalizeEmail(email);
        limiter.check("login",normalized,8,120);
        var account=repository.accountByEmail(normalized);
        String hash=account.map(AuthRepository.Account::passwordHash).orElse(dummyHash);
        boolean match=validPassword(password) && passwords.matches(password,hash);
        if (!match || account.isEmpty() || account.get().passwordHash()==null || !"ACTIVE".equals(account.get().status()))
            throw unauthorized();
        UUID user=account.get().id(), session=UUID.randomUUID();
        String token=newRefresh(session);
        if (!repository.createSession(user,session,hash(token))) throw unauthorized();
        return tokens(user,session,token);
    }

    public Tokens refresh(String token) {
        if (token==null || !token.matches("[0-9a-fA-F-]{36}\\.[A-Za-z0-9_-]{43}")) throw unauthorized();
        UUID session;
        try { session=UUID.fromString(token.substring(0,36)); }
        catch (IllegalArgumentException ex) { throw unauthorized(); }
        limiter.check("refresh",session.toString(),30,240);
        String next=newRefresh(session);
        var rotated=repository.rotate(session,hash(token),hash(next)).orElseThrow(AuthService::unauthorized);
        return tokens(rotated.userId(),rotated.sessionId(),next);
    }

    private String newRefresh(UUID session) {
        byte[] bytes=new byte[32]; random.nextBytes(bytes);
        return session+"."+Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    static String hash(String token) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.US_ASCII))); }
        catch (java.security.NoSuchAlgorithmException ex) { throw new IllegalStateException(ex); }
    }

    private Tokens tokens(UUID user,UUID session,String refresh) {
        Instant now=Instant.now();
        var claims=JwtClaimsSet.builder().issuer(SecurityConfig.ISSUER).audience(List.of(SecurityConfig.AUDIENCE))
            .subject(user.toString()).issuedAt(now).expiresAt(now.plusSeconds(600))
            .id(UUID.randomUUID().toString()).claim("sid",session.toString()).claim("typ","access").build();
        String access=encoder.encode(JwtEncoderParameters.from(JwsHeader.with(MacAlgorithm.HS256).build(),claims)).getTokenValue();
        return new Tokens(access,refresh,"Bearer",600);
    }

    static ResponseStatusException unauthorized() {
        return new ResponseStatusException(HttpStatus.UNAUTHORIZED,"Invalid credentials or session");
    }
}
