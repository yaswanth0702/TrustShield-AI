package com.trustshield;

import jakarta.validation.constraints.*;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;

public final class ScanModels {
    private ScanModels() {}
    public record Request(@NotNull @Pattern(regexp="TEXT|URL|SMS|URL_ML") String type,
                          @NotBlank @Size(max=20000) String content) {}
    public record Detection(Integer score, String level, List<String> evidence, String method) {}
    public record Result(UUID id, String type, Integer score, String level, List<String> evidence,
                         String method, OffsetDateTime createdAt) {}
}
