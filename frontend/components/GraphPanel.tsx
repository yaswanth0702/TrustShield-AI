import {useEffect,useRef,useState,type FormEvent} from 'react';
import {Session,jsonBody,errorText,kindLabel,type Scan} from '../lib/api';

type GraphNode={id:string;kind:string};
type Graph={status:string;revision:number;nodes:GraphNode[];edges:{source:string;target:string}[];clusters:{scanIds:string[]}[];related:{scanId:string;sharedIdentifiers:number;similarity:number;sharedKinds:string[]}[];traversal:string[];truncated:boolean;explanation:string};
function short(id:string){return id.includes(':')?id.split(':')[0]+' '+id.split(':')[1].slice(0,8):'Scan '+id.slice(0,8);}
function Diagram({graph,onSelect}:{graph:Graph;onSelect:(id:string)=>void}){
  const scans=graph.nodes.filter(n=>n.kind==='SCAN'),entities=graph.nodes.filter(n=>n.kind!=='SCAN');
  const locations=new Map<string,{x:number;y:number}>();
  scans.forEach((n,i)=>locations.set(n.id,{x:130,y:55+i*48}));
  entities.forEach((n,i)=>locations.set(n.id,{x:510,y:55+i*48}));
  const height=100+Math.max(scans.length,entities.length)*48;
  return <><div className="graph-scroll"><svg role="img" aria-label="Reviewed scan and identifier relationships" viewBox={'0 0 640 '+height} width="640" height={height}>
    <text x="130" y="22" textAnchor="middle" className="graph-heading">Saved scans</text><text x="510" y="22" textAnchor="middle" className="graph-heading">Reviewed identifiers</text>
    {graph.edges.map(e=>{const a=locations.get(e.source),b=locations.get(e.target);return a&&b?<line key={e.source+e.target} x1={a.x+92} y1={a.y} x2={b.x-92} y2={b.y} className="graph-edge"/>:null;})}
    {graph.nodes.map(n=>{const pos=locations.get(n.id)!;return <g key={n.id}><rect x={pos.x-92} y={pos.y-15} width="184" height="30" rx="7" className={n.kind==='SCAN'?'graph-scan':'graph-entity'}/><text x={pos.x} y={pos.y+4} textAnchor="middle" className="graph-label">{short(n.id)}</text></g>;})}
  </svg></div><div className="graph-nodes" aria-label="Select a scan to explore">{scans.map(n=><button key={n.id} className="secondary" onClick={()=>onSelect(n.id)}>{short(n.id)}</button>)}</div></>;
}
export function GraphPanel({session,records}:{session:Session;records:Scan[]}){
 const [scan,setScan]=useState(''),[domain,setDomain]=useState(''),[template,setTemplate]=useState(''),[extra,setExtra]=useState(''),[reviewed,setReviewed]=useState(false),[start,setStart]=useState(''),[depth,setDepth]=useState(4),[strategy,setStrategy]=useState('BFS'),[data,setData]=useState<Graph|null>(null),[revision,setRevision]=useState(0),[busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[refresh,setRefresh]=useState(0);
 const seq=useRef(0),mutation=useRef(false);
 const live=useRef(true);
 useEffect(()=>{live.current=true;return()=>{live.current=false;};},[]);
 useEffect(()=>{
   const current=++seq.current;let timer:ReturnType<typeof setTimeout>|undefined;let stopped=false;
   setData(null);
   async function poll(){
     try{
       const query=new URLSearchParams({depth:String(depth),strategy});if(start)query.set('start',start);
       const graph=await session.json<Graph>('/api/graph?'+query);
       if(stopped||current!==seq.current)return;
       if(graph.revision>=revision)setData(graph);
       if(graph.status==='PENDING'||graph.revision<revision)timer=setTimeout(poll,2500);
     }catch(e){if(!stopped&&current===seq.current)setNotice(errorText(e));}
   }
   if(!busy)void poll();
   return()=>{stopped=true;if(timer)clearTimeout(timer);};
 },[session,start,depth,strategy,refresh,revision,busy]);
 async function mutate(work:()=>Promise<{revision:number}>,message:string){
   if(mutation.current)return;mutation.current=true;seq.current++;setBusy(true);setData(null);setNotice('');
   try{const res=await work();if(live.current){setRevision(res.revision);setRefresh(x=>x+1);setNotice(message);setDomain('');setTemplate('');setExtra('');setReviewed(false);}}
   catch(e){if(live.current)setNotice(errorText(e));}
   finally{mutation.current=false;if(live.current)setBusy(false);}
 }
 function save(e:FormEvent){
   e.preventDefault();if(!reviewed||!scan||(!domain.trim()&&!template.trim()&&!extra.trim()))return;
   const entities=[{kind:'DOMAIN',value:domain.trim()},{kind:'TEMPLATE',value:template.trim()},{kind:'DOMAIN',value:extra.trim()}].filter(x=>x.value);
   if(!window.confirm('Replace all reviewed identifiers for this scan?'))return;
   void mutate(()=>session.json<{revision:number}>('/api/graph/scans/'+encodeURIComponent(scan),jsonBody({entities,reviewed:true},'PUT')),'Review saved. Waiting for graph synchronization.');
 }
 function clear(){
   if(!scan||!reviewed||!window.confirm('Remove all reviewed identifiers for this scan?'))return;
   void mutate(()=>session.json<{revision:number}>('/api/graph/scans/'+encodeURIComponent(scan),jsonBody({entities:[],reviewed:true},'PUT')),'Reviewed identifiers removed.');
 }
 return <><section className="card"><h2>Review identifiers</h2><p className="muted">Link a saved scan to domains or a reusable, non-sensitive template label you have reviewed. No website is visited. Raw identifiers are not stored; links use private fingerprints. Replacing or removing a review changes the relationship graph, not your original risk assessment.</p>
 <form onSubmit={save} className="graph-form"><fieldset disabled={busy}><div className="field"><label htmlFor="graph-scan">Saved scan</label><select id="graph-scan" value={scan} required onChange={e=>{setScan(e.target.value);setReviewed(false);setDomain('');setExtra('');setTemplate('');}}><option value="">Select a recent scan</option>{records.map(s=><option value={s.id} key={s.id}>{kindLabel(s.type)} · {s.id.slice(0,8)} · {new Date(s.createdAt).toLocaleString()}</option>)}{scan&&!records.some(s=>s.id===scan)&&<option value={scan}>{short(scan)}</option>}</select></div>
 <div className="field"><label htmlFor="graph-domain">Domain (optional)</label><input id="graph-domain" maxLength={250} placeholder="example.invalid" value={domain} onChange={e=>setDomain(e.target.value)}/></div>
 <div className="field"><label htmlFor="graph-template">Non-sensitive template label (optional)</label><input id="graph-template" maxLength={250} placeholder="e.g. gift-card-prize-template" value={template} onChange={e=>setTemplate(e.target.value)}/></div>
 <div className="field"><label htmlFor="graph-extra">Second domain (optional)</label><input id="graph-extra" maxLength={250} value={extra} onChange={e=>setExtra(e.target.value)}/></div>
 <label className="check"><input type="checkbox" required checked={reviewed} onChange={e=>setReviewed(e.target.checked)}/>I reviewed these associations. They are observations, not proof of fraud or common ownership.</label>
 <div className="graph-actions"><button className="primary" type="submit" disabled={!scan||!reviewed||(!domain.trim()&&!template.trim()&&!extra.trim())}>Save reviewed links</button><button className="secondary" type="button" disabled={!scan||!reviewed} onClick={clear}>Remove links</button></div></fieldset></form>
 <p role="status" className="notice">{notice}</p></section>
 <section className="card"><div className="section-head"><div><h2>Relationship graph</h2><p className="small muted">Your own reviewed associations only. Up to 50 visible nodes, four hops and 100 reviewed scans.</p></div><button className="secondary" disabled={busy} onClick={()=>setRefresh(x=>x+1)}>Refresh graph</button></div>
 <div className="filters"><div className="field"><label htmlFor="graph-start">Explore from scan</label><select id="graph-start" value={start} onChange={e=>setStart(e.target.value)}><option value="">All reviewed scans</option>{Array.from(new Set([...records.map(s=>s.id),...(data?.clusters.flatMap(c=>c.scanIds)??[]),...(data?.nodes.filter(n=>n.kind==='SCAN').map(n=>n.id)??[]),...(start?[start]:[])])).map(id=><option key={id} value={id}>{short(id)}</option>)}</select></div><div className="field"><label htmlFor="graph-strategy">Traversal</label><select id="graph-strategy" value={strategy} onChange={e=>setStrategy(e.target.value)}><option>BFS</option><option>DFS</option></select></div><div className="field"><label htmlFor="graph-depth">Maximum hops</label><select id="graph-depth" value={depth} onChange={e=>setDepth(Number(e.target.value))}>{[1,2,3,4].map(n=><option key={n}>{n}</option>)}</select></div></div>
 {!data?<p className="empty">Loading relationship graph…</p>:data.status!=='READY'?<div className="empty"><p>{data.status==='PENDING'?'Synchronizing reviewed links…':'Graph unavailable. Your scans still work.'}</p><button className="secondary" disabled={busy} onClick={()=>void mutate(()=>session.json<{revision:number}>('/api/graph/rebuild',{method:'POST'}),'Rebuild requested.')}>Rebuild graph</button></div>:<>
 <p className="callout">{data.explanation}</p>
 {data.nodes.length?<Diagram graph={data} onSelect={id=>{setStart(id);setScan(id);setReviewed(false);setDomain('');setTemplate('');setExtra('');}}/>:<p className="empty">No reviewed relationships in this view.</p>}
 {data.truncated&&<p className="small muted">Display limited by hop or node bound. Cluster and similarity summaries use the full bounded owner graph.</p>}
 <h3>Connected groups ({data.clusters.length})</h3>{data.clusters.map(c=><p className="graph-group" key={c.scanIds[0]}>{c.scanIds.length} linked scans: {c.scanIds.map(short).join(', ')}</p>)}
 {start&&<><h3>Direct similarity</h3>{data.related.length?data.related.map(item=><article className="record" key={item.scanId}><div className="record-main"><strong>{short(item.scanId)}</strong><span className="small muted">{item.sharedIdentifiers} shared identifier(s) · {item.sharedKinds.join(', ')}</span></div><span>{Math.round(item.similarity*100)}% overlap</span><button className="secondary" onClick={()=>setStart(item.scanId)}>Explore</button></article>):<p>No direct shared identifiers.</p>}<p className="small muted">Jaccard overlap measures shared labels, not probability of fraud.</p></>}
 </>}</section></>;
}
