package com.trustshield;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    private final AuthService service;
    private final AuthRepository repository;
    public AuthController(AuthService service,AuthRepository repository) { this.service=service; this.repository=repository; }

    record Credentials(@NotBlank @Email @Size(max=320) String email,
                       @NotNull @Size(min=1,max=72) String password) {}
    record Registration(@NotBlank @Email @Size(max=320) String email,
                        @NotNull @Size(min=1,max=72) String password,
                        @Size(max=100) String fullName, Boolean acceptTerms, @Size(max=72) String confirmPassword) {}
    record Name(@NotBlank @Size(max=100) String fullName) {}
    record Refresh(@NotBlank @Size(max=100) String refreshToken) {}
    record Profile(UUID id,String email,String role,String fullName,boolean emailVerified) {}

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String,String> register(@Valid @RequestBody Registration request) {
        service.register(request.email(),request.password(),request.fullName(),request.acceptTerms(),request.confirmPassword());
        return Map.of("status","registered");
    }

    @PostMapping("/login")
    public ResponseEntity<AuthService.Tokens> login(@Valid @RequestBody Credentials request) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(service.login(request.email(),request.password()));
    }

    @PostMapping("/refresh")
    public ResponseEntity<AuthService.Tokens> refresh(@Valid @RequestBody Refresh request) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(service.refresh(request.refreshToken()));
    }

    @GetMapping("/me")
    public ResponseEntity<Profile> me(@AuthenticationPrincipal Jwt jwt) {
        var a=repository.activeSession(UUID.fromString(jwt.getSubject()),UUID.fromString(jwt.getClaimAsString("sid")))
            .orElseThrow(AuthService::unauthorized);
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(new Profile(a.id(),a.email(),a.role(),a.fullName(),a.emailVerified()));
    }

    @PatchMapping("/me")
    public ResponseEntity<Profile> update(@AuthenticationPrincipal Jwt jwt,@Valid @RequestBody Name request) {
        repository.updateName(UUID.fromString(jwt.getSubject()),service.cleanName(request.fullName()));
        return me(jwt);
    }

    @PostMapping("/logout")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void logout(@AuthenticationPrincipal Jwt jwt) {
        repository.revoke(UUID.fromString(jwt.getSubject()),UUID.fromString(jwt.getClaimAsString("sid")));
    }
}
