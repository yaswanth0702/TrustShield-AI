package com.trustshield;

import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
public class ApiDocumentationController {
    @GetMapping("/api/docs/openapi.yaml")
    public ResponseEntity<Resource> contract(){
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("application/yaml"))
            .body(new ClassPathResource("openapi/current.yaml"));
    }
}
