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
    record Refresh(@NotBlank @Size(max=100) String refreshToken) {}
    record Profile(UUID id,String email,String role) {}

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String,String> register(@Valid @RequestBody Credentials request) {
        service.register(request.email(),request.password());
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
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(new Profile(a.id(),a.email(),a.role()));
    }

    @PostMapping("/logout")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void logout(@AuthenticationPrincipal Jwt jwt) {
        repository.revoke(UUID.fromString(jwt.getSubject()),UUID.fromString(jwt.getClaimAsString("sid")));
    }
}
