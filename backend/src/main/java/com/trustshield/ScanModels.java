package com.trustshield;

import jakarta.validation.constraints.*;
import com.fasterxml.jackson.annotation.JsonInclude;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;

public final class ScanModels {
    private ScanModels() {}
    public record Request(@NotNull @Pattern(regexp="TEXT|URL|SMS|URL_ML|SMS_RISK|URL_RISK") String type,
                          @NotBlank @Size(max=20000) String content) {}
    public record Detection(Integer score, String level, List<String> evidence, String method,
                            @JsonInclude(JsonInclude.Include.NON_NULL) RiskReport riskReport) {
        public Detection(Integer score,String level,List<String> evidence,String method){this(score,level,evidence,method,null);}
    }
    public record Result(UUID id, String type, Integer score, String level, List<String> evidence,
                         String method, OffsetDateTime createdAt,
                         @JsonInclude(JsonInclude.Include.NON_NULL) RiskReport riskReport) {
        public Result(UUID id,String type,Integer score,String level,List<String> evidence,String method,OffsetDateTime createdAt){
            this(id,type,score,level,evidence,method,createdAt,null);
        }
    }
}
