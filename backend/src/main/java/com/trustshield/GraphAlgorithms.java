package com.trustshield;
import java.util.*;
public final class GraphAlgorithms {
    private GraphAlgorithms(){}
    private static String entity(GraphModels.Link l){return l.kind()+":"+l.fingerprint();}
    public static GraphModels.View analyze(GraphModels.Snapshot snapshot,String start,int depth,String strategy){
        var adjacency=new TreeMap<String,Set<String>>();
        var types=new TreeMap<String,String>();
        var byScan=new TreeMap<String,Set<String>>();
        for(var l:snapshot.links()){
            String s=l.scanId(),e=entity(l);
            types.put(s,"SCAN");types.put(e,l.kind());
            adjacency.computeIfAbsent(s,k->new TreeSet<>()).add(e);
            adjacency.computeIfAbsent(e,k->new TreeSet<>()).add(s);
            byScan.computeIfAbsent(s,k->new TreeSet<>()).add(e);
        }
        var union=new UnionFind(types.keySet());
        for(var entry:adjacency.entrySet())for(String to:entry.getValue())union.join(entry.getKey(),to);
        var grouped=new TreeMap<String,List<String>>();
        for(String s:byScan.keySet())grouped.computeIfAbsent(union.root(s),k->new ArrayList<>()).add(s);
        var clusters=grouped.values().stream().filter(v->v.size()>1).map(GraphModels.Cluster::new)
            .sorted(Comparator.comparing(c->c.scanIds().get(0))).toList();
        var related=new ArrayList<GraphModels.Related>();
        if(start!=null&&byScan.containsKey(start)){
            var source=byScan.get(start);
            for(var entry:byScan.entrySet()){
                if(entry.getKey().equals(start))continue;
                var common=new TreeSet<>(source);common.retainAll(entry.getValue());
                if(common.isEmpty())continue;
                int total=source.size()+entry.getValue().size()-common.size();
                related.add(new GraphModels.Related(entry.getKey(),common.size(),(double)common.size()/total,
                    common.stream().map(types::get).distinct().toList()));
            }
            related.sort(Comparator.comparingDouble(GraphModels.Related::similarity).reversed().thenComparing(GraphModels.Related::scanId));
        }
        var visible=new LinkedHashSet<String>();boolean truncated=false;
        if(start!=null&&adjacency.containsKey(start)){
            var distance=new HashMap<String,Integer>();var queue=new ArrayDeque<String>();
            distance.put(start,0);queue.add(start);
            while(!queue.isEmpty()){
                String at=queue.removeFirst();int d=distance.get(at);
                if(d>=depth)continue;
                for(String next:adjacency.get(at)){
                    if(!distance.containsKey(next)){distance.put(next,d+1);queue.addLast(next);}
                }
            }
            for(String at:distance.keySet())for(String next:adjacency.get(at))if(!distance.containsKey(next))truncated=true;
            var frontier=new ArrayDeque<String>();frontier.add(start);
            while(!frontier.isEmpty()){
                String at=frontier.removeFirst();if(visible.contains(at))continue;
                if(visible.size()==50){truncated=true;break;}
                visible.add(at);
                var neighbors=new ArrayList<>(adjacency.get(at));
                if("DFS".equals(strategy))Collections.reverse(neighbors);
                for(String next:neighbors)if(distance.containsKey(next)&&!visible.contains(next)){
                    if("DFS".equals(strategy))frontier.addFirst(next);else frontier.addLast(next);
                }
            }
        }else if(start==null){
            for(var l:snapshot.links()){
                int needed=(visible.contains(l.scanId())?0:1)+(visible.contains(entity(l))?0:1);
                if(visible.size()+needed>50){truncated=true;continue;}
                visible.add(l.scanId());visible.add(entity(l));
            }
        }
        var nodes=visible.stream().map(id->new GraphModels.Node(id,types.get(id))).toList();
        var edges=snapshot.links().stream().filter(l->visible.contains(l.scanId())&&visible.contains(entity(l)))
            .map(l->new GraphModels.Edge(l.scanId(),entity(l))).distinct().toList();
        return new GraphModels.View("READY",snapshot.revision(),nodes,edges,clusters,List.copyOf(related),
            List.copyOf(visible),truncated,"Owner-reviewed shared identifiers only. Links and similarity are not evidence of fraud or common control.");
    }
    static class UnionFind {
        private final Map<String,String> parent=new HashMap<>();
        private final Map<String,Integer> size=new HashMap<>();
        UnionFind(Collection<String> keys){for(String k:keys){parent.put(k,k);size.put(k,1);}}
        String root(String x){String p=parent.get(x);if(!p.equals(x))parent.put(x,root(p));return parent.get(x);}
        void join(String a,String b){a=root(a);b=root(b);if(a.equals(b))return;
            if(size.get(a)<size.get(b)){String t=a;a=b;b=t;}
            parent.put(b,a);size.put(a,size.get(a)+size.get(b));}
    }
}
