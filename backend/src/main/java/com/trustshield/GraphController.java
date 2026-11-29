package com.trustshield;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/graph")
public class GraphController {
    private final GraphRepository repo;private final GraphProjection graph;private final IdempotencyFingerprint hmac;private final AuthRateLimiter limiter;
    public GraphController(GraphRepository repo,GraphProjection graph,IdempotencyFingerprint hmac,AuthRateLimiter limiter){
        this.repo=repo;this.graph=graph;this.hmac=hmac;this.limiter=limiter;
    }
    record Identifier(@NotBlank @Pattern(regexp="DOMAIN|TEMPLATE") String kind,@NotBlank @Size(max=250) String value){}
    record Review(@NotNull @Size(max=3) List<@NotNull @Valid Identifier> entities,@AssertTrue boolean reviewed){}
    private UUID owner(Jwt jwt){return UUID.fromString(jwt.getSubject());}
    @PutMapping("/scans/{id}")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public Map<String,Long> review(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id,@Valid @RequestBody Review request){
        UUID owner=owner(jwt);limiter.check("graph-write",owner.toString(),20,120);
        var links=new LinkedHashSet<GraphModels.Link>();
        for(var entity:request.entities()){
            String normalized=GraphIdentifier.normalize(entity.kind(),entity.value());
            links.add(new GraphModels.Link(id.toString(),entity.kind(),hmac.digest("graph-v1:"+owner+":"+entity.kind(),normalized)));
        }
        return Map.of("revision",repo.review(owner,id,List.copyOf(links)));
    }
    @PostMapping("/rebuild")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public Map<String,Long> rebuild(@AuthenticationPrincipal Jwt jwt){
        UUID owner=owner(jwt);limiter.check("graph-write",owner.toString(),20,120);
        return Map.of("revision",repo.rebuild(owner));
    }
    @GetMapping
    public GraphModels.View view(@AuthenticationPrincipal Jwt jwt,@RequestParam(required=false) UUID start,
         @RequestParam(defaultValue="4") int depth,@RequestParam(defaultValue="BFS") String strategy){
        if(depth<1||depth>4||!Set.of("BFS","DFS").contains(strategy))throw new ApiException(HttpStatus.BAD_REQUEST,"INVALID_GRAPH_QUERY");
        UUID owner=owner(jwt);limiter.check("graph-read",owner.toString(),60,300);
        var expected=repo.snapshot(owner);
        if(expected.revision()==0)return GraphAlgorithms.analyze(expected,start==null?null:start.toString(),depth,strategy);
        try{
            var projected=graph.read(owner);
            if(projected.isEmpty()||projected.get().revision()!=expected.revision()||
              !new HashSet<>(projected.get().links()).equals(new HashSet<>(expected.links()))||
              repo.revision(owner)!=expected.revision())return empty("PENDING",expected.revision());
            return GraphAlgorithms.analyze(projected.get(),start==null?null:start.toString(),depth,strategy);
        }catch(org.neo4j.driver.exceptions.Neo4jException ex){return empty("UNAVAILABLE",expected.revision());}
    }
    private GraphModels.View empty(String status,long rev){
        return new GraphModels.View(status,rev,List.of(),List.of(),List.of(),List.of(),List.of(),false,
            "Graph is unavailable or awaiting synchronization; no relationship conclusion is possible.");
    }
}
