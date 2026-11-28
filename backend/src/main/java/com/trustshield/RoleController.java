package com.trustshield;
import java.util.Map;
import org.springframework.web.bind.annotation.*;

@RestController
public class RoleController {
    @GetMapping("/api/admin/status")
    public Map<String,String> admin() { return Map.of("status","authorized"); }
    @GetMapping("/api/analyst/status")
    public Map<String,String> analyst() { return Map.of("status","authorized"); }
}
