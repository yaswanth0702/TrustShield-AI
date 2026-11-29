package com.trustshield;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GraphAlgorithmsTest {
    static GraphModels.Link link(String scan,String kind,String fingerprint){return new GraphModels.Link(scan,kind,fingerprint);}
    static GraphModels.Snapshot fixture(){return new GraphModels.Snapshot(7,List.of(
        link("a","DOMAIN","x"),link("a","TEMPLATE","t"),link("b","DOMAIN","x"),
        link("b","DOMAIN","y"),link("c","DOMAIN","y"),link("d","DOMAIN","z")));}
    @Test void clustersAndDirectSimilarity(){
        var graph=GraphAlgorithms.analyze(fixture(),"a",4,"BFS");
        assertEquals(List.of("a","b","c"),graph.clusters().get(0).scanIds());
        assertEquals(1,graph.related().size());
        assertEquals("b",graph.related().get(0).scanId());
        assertEquals(1.0/3,graph.related().get(0).similarity(),0.0001);
        assertEquals(List.of("DOMAIN"),graph.related().get(0).sharedKinds());
        assertFalse(graph.nodes().stream().anyMatch(n->n.id().equals("d")));
    }
    @Test void traversalIsBoundedAndDeterministic(){
        var bfs=GraphAlgorithms.analyze(fixture(),"a",2,"BFS");
        var dfs=GraphAlgorithms.analyze(fixture(),"a",2,"DFS");
        assertEquals(new HashSet<>(bfs.traversal()),new HashSet<>(dfs.traversal()));
        assertEquals(4,bfs.nodes().size());
        assertEquals("a",bfs.traversal().get(0));
        assertTrue(bfs.truncated());
        assertFalse(bfs.traversal().contains("c"));
        assertEquals(bfs,GraphAlgorithms.analyze(fixture(),"a",2,"BFS"));
    }
    @Test void capAndEmpty(){
        var links=new ArrayList<GraphModels.Link>();
        for(int i=0;i<100;i++)links.add(link("scan"+i,"DOMAIN","shared"));
        var graph=GraphAlgorithms.analyze(new GraphModels.Snapshot(1,links),"scan0",4,"BFS");
        assertEquals(50,graph.nodes().size());
        assertEquals(100,graph.clusters().get(0).scanIds().size());
        assertTrue(graph.truncated());
        assertTrue(GraphAlgorithms.analyze(new GraphModels.Snapshot(0,List.of()),null,4,"BFS").nodes().isEmpty());
    }
    @Test void normalizationAndRejection(){
        assertEquals("example.invalid",GraphIdentifier.normalize("DOMAIN"," EXAMPLE.Invalid. "));
        assertEquals("xn--bcher-kva.example",GraphIdentifier.normalize("DOMAIN","bücher.example"));
        assertEquals("gift card template",GraphIdentifier.normalize("TEMPLATE"," Gift  Card TEMPLATE "));
        for(String s:List.of("https://example.invalid","127.0.0.1","a@b.example","foo.example/path","localhost","bad..example"))
            assertThrows(ApiException.class,()->GraphIdentifier.normalize("DOMAIN",s));
        assertThrows(ApiException.class,()->GraphIdentifier.normalize("TEMPLATE","short"));
        assertThrows(ApiException.class,()->GraphIdentifier.normalize("TEMPLATE","hello\nworld"));
    }
}
