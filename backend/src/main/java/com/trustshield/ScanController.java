package com.trustshield;

import jakarta.validation.Valid;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/scans")
public class ScanController {
    private final ScanService service;
    public ScanController(ScanService service) { this.service=service; }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ScanModels.Result scan(@AuthenticationPrincipal Jwt jwt,
        @Valid @RequestBody ScanModels.Request request,
        @RequestHeader(value="Idempotency-Key",required=false) String key) {
        return service.scan(owner(jwt),request,key);
    }

    @GetMapping("/{id}")
    public ScanModels.Result get(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id) {
        return service.get(owner(jwt),id);
    }

    @GetMapping
    public List<ScanModels.Result> history(@AuthenticationPrincipal Jwt jwt,@RequestParam(defaultValue="20") int limit) {
        return service.history(owner(jwt),limit);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id) {
        service.delete(owner(jwt),id);
    }

    private UUID owner(Jwt jwt) { return UUID.fromString(jwt.getSubject()); }
}
