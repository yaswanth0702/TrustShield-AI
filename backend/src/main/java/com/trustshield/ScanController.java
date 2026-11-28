package com.trustshield;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.time.OffsetDateTime;
import java.util.*;
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/scans")
public class ScanController {
    private final ScanRepository repository;
    private final IdempotencyFingerprint fingerprint;
    private final RestClient detector;

    public ScanController(ScanRepository repository, IdempotencyFingerprint fingerprint,
                          @Value("${DETECTOR_URL:http://localhost:8000}") String url) {
        this.repository = repository;
        this.fingerprint = fingerprint;
        var factory = new JdkClientHttpRequestFactory(HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build());
        factory.setReadTimeout(Duration.ofSeconds(8));
        this.detector = RestClient.builder().baseUrl(url).requestFactory(factory).build();
    }
    public record Request(@NotNull @Pattern(regexp="TEXT|URL|SMS") String type,
                          @NotBlank @Size(max=20000) String content) {}
    public record Detection(Integer score, String level, List<String> evidence, String method) {}
    public record Result(UUID id, String type, Integer score, String level, List<String> evidence, String method, OffsetDateTime createdAt) {}

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Result scan(@AuthenticationPrincipal Jwt jwt, @Valid @RequestBody Request request,
                       @RequestHeader(value="Idempotency-Key", required=false) String key) {
        if (key != null && !key.matches("[A-Za-z0-9._:-]{16,128}"))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid idempotency key");
        UUID owner = UUID.fromString(jwt.getSubject());
        if (key == null) key = UUID.randomUUID().toString();
        String hash = fingerprint.digest(request.type(), request.content());
        var previous = repository.replay(owner, key, hash);
        if (previous.isPresent()) return previous.get();

        Detection detection;
        try {
            detection = detector.post().uri("/analyze").body(request).retrieve().body(Detection.class);
        } catch (RestClientResponseException ex) {
            if (ex.getStatusCode().value() == 422) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid scan input");
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Detector unavailable");
        } catch (RestClientException ex) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Detector unavailable");
        }
        if (detection == null || detection.score() == null || detection.score() < 0 || detection.score() > 100 ||
            detection.evidence() == null || detection.evidence().size() > 100 ||
            detection.evidence().stream().anyMatch(e -> e == null || e.isBlank() || e.length() > 1000) ||
            detection.level() == null || !Set.of("HIGH","REVIEW","LIMITED_SIGNALS","SPAM_SIGNALS",
                "LIMITED_SPAM_SIGNALS","INCONCLUSIVE").contains(detection.level()) ||
            detection.method() == null || detection.method().isBlank() || detection.method().length() > 40)
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Invalid detector response");
        return repository.save(owner, request.type(), detection, key, hash);
    }

    @GetMapping("/{id}")
    public Result get(@AuthenticationPrincipal Jwt jwt, @PathVariable UUID id) {
        return repository.findById(UUID.fromString(jwt.getSubject()), id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
    @GetMapping
    public List<Result> history(@AuthenticationPrincipal Jwt jwt, @RequestParam(defaultValue="20") int limit) {
        if (limit < 1 || limit > 100) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        return repository.history(UUID.fromString(jwt.getSubject()),limit);
    }
    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id) {
        if (!repository.delete(UUID.fromString(jwt.getSubject()),id))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
}
