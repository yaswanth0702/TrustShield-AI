package com.trustshield;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.time.OffsetDateTime;
import java.util.*;
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/scans")
public class ScanController {
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final RestClient detector;
    public ScanController(JdbcTemplate db, ObjectMapper json, @Value("${DETECTOR_URL:http://localhost:8000}") String url) {
        this.db = db;
        this.json = json;
        var factory = new JdkClientHttpRequestFactory(HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build());
        factory.setReadTimeout(Duration.ofSeconds(8));
        this.detector = RestClient.builder().baseUrl(url).requestFactory(factory).build();
    }
    public record Request(@NotNull @Pattern(regexp="TEXT|URL|SMS") String type,
                          @NotBlank @Size(max=20000) String content) {}
    public record Detection(int score, String level, List<String> evidence, String method) {}
    public record Result(UUID id, String type, int score, String level, List<String> evidence, String method, OffsetDateTime createdAt) {}

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Result scan(@Valid @RequestBody Request request) throws Exception {
        Detection result;
        try {
            result = detector.post().uri("/analyze").body(request).retrieve().body(Detection.class);
        } catch (RestClientResponseException ex) {
            if (ex.getStatusCode().value() == 422) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid scan input");
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Detector unavailable");
        } catch (RestClientException ex) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Detector unavailable");
        }
        if (result == null || result.score() < 0 || result.score() > 100 || result.evidence() == null || result.level() == null || result.method() == null)
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Invalid detector response");
        UUID id = UUID.randomUUID();
        OffsetDateTime created = OffsetDateTime.now();
        db.update("INSERT INTO scans(id,kind,score,level,evidence,method,created_at) VALUES(?,?,?,?,?,?,?)",
            id, request.type(), result.score(), result.level(), json.writeValueAsString(result.evidence()), result.method(), created);
        return new Result(id, request.type(), result.score(), result.level(), result.evidence(), result.method(), created);
    }

    @GetMapping("/{id}")
    public Result get(@PathVariable UUID id) {
        return db.query("SELECT * FROM scans WHERE id=?", (rs, row) -> {
            try {
                List<String> evidence = json.readValue(rs.getString("evidence"), json.getTypeFactory().constructCollectionType(List.class, String.class));
                return new Result(id, rs.getString("kind"), rs.getInt("score"), rs.getString("level"), evidence, rs.getString("method"), rs.getObject("created_at", OffsetDateTime.class));
            } catch (Exception ex) { throw new IllegalStateException("Invalid stored scan result", ex); }
        }, id).stream().findFirst().orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
