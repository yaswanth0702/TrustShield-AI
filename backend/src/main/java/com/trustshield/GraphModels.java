package com.trustshield;
import java.util.List;
import java.util.UUID;
public final class GraphModels {
    private GraphModels(){}
    public record Link(String scanId,String kind,String fingerprint){}
    public record Snapshot(long revision,List<Link> links){}
    public record Node(String id,String kind){}
    public record Edge(String source,String target){}
    public record Cluster(List<String> scanIds){}
    public record Related(String scanId,int sharedIdentifiers,double similarity,List<String> sharedKinds){}
    public record View(String status,long revision,List<Node> nodes,List<Edge> edges,List<Cluster> clusters,
                       List<Related> related,List<String> traversal,boolean truncated,String explanation){}
    public record Event(UUID id,UUID owner){}
}
