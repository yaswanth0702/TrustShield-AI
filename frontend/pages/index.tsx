import Head from 'next/head';
import {useEffect,useRef,useState,type FormEvent,type ReactNode} from 'react';
import {Auth} from '../components/Auth';
import {MediaPanel} from '../components/MediaPanel';
import {GraphPanel} from '../components/GraphPanel';
import {Report,Status} from '../components/Report';
import {Session,errorText,high,human,kindLabel,kinds,jsonBody,type Scan,type Job,type Profile} from '../lib/api';

type View='Overview'|'New scan'|'Scan history'|'Background jobs'|'Settings'|'Relationship graph'|'Media inspection';
const nav:View[]=['Overview','New scan','Scan history','Background jobs','Relationship graph','Media inspection','Settings'];
function Glyph({name}:{name:string}){
  const paths:Record<string,ReactNode>={
    shield:<><path d="M12 3 4 6v6c0 5 4 8 8 10 4-2 8-5 8-10V6z"/><path d="m8 12 3 3 5-6"/></>,
    Overview:<><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></>,
    'New scan':<><circle cx="10" cy="10" r="6"/><path d="m15 15 6 6M10 7v6M7 10h6"/></>,
    'Scan history':<><circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/></>,
    'Background jobs':<><path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/></>,
    Settings:<><circle cx="12" cy="12" r="3"/><path d="m10 3-1 3-3 1-3 3 2 2-2 3 3 3 3-1 1 4h4l1-4 3 1 3-3-2-3 2-2-3-3-3-1-1-3z"/></>,
  };
  return <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]??paths.shield}</svg>;
}
function Brand(){return <div className="brand"><span className="brand-mark"><Glyph name="shield"/></span><div>TrustShield <span>AI</span><small>LOCAL PREVIEW</small></div></div>;}
function History({records,loading,error,onReload,onView,onDelete,compact=false}:{records:Scan[];loading:boolean;error:string;onReload:()=>void;onView:(id:string)=>void;onDelete:(id:string)=>void;compact?:boolean}){
 const [search,setSearch]=useState(''),[kind,setKind]=useState('ALL'),[level,setLevel]=useState('ALL');
 const rows=records.filter(s=>(kind==='ALL'||s.type===kind)&&(level==='ALL'||(level==='HIGH'?high(s.level):!high(s.level)))&&[s.id,kindLabel(s.type),human(s.level),s.method].join(' ').toLowerCase().includes(search.toLowerCase()));
 return <section className="card" aria-labelledby="history-title"><div className="section-head"><div><h2 id="history-title">{compact?'Recent scans':'Scan history'}</h2><p className="small muted">Latest 20 saved assessments. Filters apply to these records.</p></div><button className="secondary" onClick={onReload} disabled={loading}>{loading?'Refreshing…':'Refresh history'}</button></div>
 {!compact&&<div className="filters"><div className="field"><label htmlFor="history-search">Search</label><input id="history-search" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Type, status, method or ID"/></div><div className="field"><label htmlFor="history-kind">Scan type</label><select id="history-kind" value={kind} onChange={e=>setKind(e.target.value)}><option value="ALL">All types</option>{kinds.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></div><div className="field"><label htmlFor="history-level">Signals</label><select id="history-level" value={level} onChange={e=>setLevel(e.target.value)}><option value="ALL">All signals</option><option value="HIGH">Strong signals</option><option value="OTHER">Other / inconclusive</option></select></div></div>}
 {error&&<p role="alert" className="notice">{error}</p>}
 <div className="record-list">{(compact?rows.slice(0,5):rows).map(s=><article className="record" key={s.id}><div className="record-main"><strong>{kindLabel(s.type)}</strong><span className="small muted">{new Date(s.createdAt).toLocaleString()}</span></div><Status value={s.level}/><div className="record-actions"><button className="secondary" onClick={()=>onView(s.id)}>View<span className="sr-only"> {s.id}</span></button><button className="quiet danger-text" onClick={()=>onDelete(s.id)}>Delete<span className="sr-only"> {s.id}</span></button></div></article>)}</div>
 {!rows.length&&<div className="empty">{loading?'Loading scans…':records.length?'No scans match these filters.':'No saved scans yet. Run your first scan.'}</div>}</section>;
}
function Settings({profile,onSave}:{profile:Profile;onSave:(name:string)=>Promise<void>}){
 const [name,setName]=useState(profile.fullName??''),[message,setMessage]=useState(''),[busy,setBusy]=useState(false);
 async function submit(e:FormEvent){e.preventDefault();if(busy)return;setBusy(true);try{await onSave(name.trim());setMessage('Profile saved.');}catch(e){setMessage(errorText(e));}finally{setBusy(false);}}
 return <section className="card settings"><h2>Account settings</h2><p className="muted">Manage your local account profile.</p><form onSubmit={submit}><div className="field"><label htmlFor="profile-name">Full name</label><input id="profile-name" required maxLength={100} value={name} onChange={e=>setName(e.target.value)}/></div><div className="field"><label htmlFor="profile-email">Email address</label><input id="profile-email" value={profile.email} readOnly/></div><p className="small muted">{profile.emailVerified?'Email verified':'Email not verified'} · Role: {profile.role}</p><button className="primary" disabled={busy}>Save changes</button><p role="status">{message}</p></form><h3>Data and privacy</h3><p>Delete saved assessments from Scan history or remove reviewed associations from Relationship graph. Use only test or non-sensitive content. Account deletion and production privacy controls are not yet available.</p></section>;
}
function Dashboard({session,profile,setProfile}:{session:Session;profile:Profile;setProfile:(p:Profile)=>void}){
 const [view,setView]=useState<View>('Overview'),[records,setRecords]=useState<Scan[]>([]),[jobs,setJobs]=useState<Job[]>([]),[historyError,setHistoryError]=useState(''),[jobError,setJobError]=useState(''),[historyLoading,setHistoryLoading]=useState(true),[jobsLoading,setJobsLoading]=useState(true),[kind,setKind]=useState('URL_RISK'),[content,setContent]=useState(''),[background,setBackground]=useState(false),[result,setResult]=useState<Scan|null>(null),[scanMessage,setScanMessage]=useState(''),[busy,setBusy]=useState(false),[logoutBusy,setLogoutBusy]=useState(false),[actionError,setActionError]=useState('');
 const sequence=useRef(0),jobFlight=useRef(false),submitFlight=useRef(false),pending=useRef<{signature:string;key:string}|null>(null),previousJobs=useRef<Job[]>([]);
 const live=useRef(true);
 const generation=session.current();
 const active=()=>live.current&&session.current()===generation;
 async function loadHistory(){
   const request=++sequence.current;setHistoryLoading(true);setHistoryError('');
   try{const data=await session.json<Scan[]>('/api/scans?limit=20');if(active()&&request===sequence.current)setRecords(data);}
   catch(e){if(active()&&request===sequence.current)setHistoryError(errorText(e));}
   finally{if(active()&&request===sequence.current)setHistoryLoading(false);}
 }
 async function loadJobs(){
   if(jobFlight.current)return;jobFlight.current=true;setJobsLoading(true);
   try{const data=await session.json<Job[]>('/api/jobs');if(!active())return;
     setJobs(data);setJobError('');
     const finished=data.some(j=>j.state==='COMPLETED'&&previousJobs.current.find(p=>p.id===j.id)?.state!=='COMPLETED');
     previousJobs.current=data;if(finished)void loadHistory();
   }catch(e){if(active())setJobError(errorText(e));}
   finally{jobFlight.current=false;if(active())setJobsLoading(false);}
 }
 useEffect(()=>{live.current=true;void loadHistory();void loadJobs();const timer=setInterval(()=>{if(document.visibilityState==='visible')void loadJobs();},3000);return()=>{live.current=false;clearInterval(timer);};},[]);
 async function openResult(id:string){
   setActionError('');
   try{const item=await session.json<Scan>('/api/scans/'+encodeURIComponent(id));if(active()){setResult(item);setScanMessage('');setView('New scan');}}
   catch(e){if(active())setActionError(errorText(e));}
 }
 async function deleteResult(id:string){
   if(!window.confirm('Delete this scan and its evidence?'))return;setActionError('');
   try{await session.json('/api/scans/'+encodeURIComponent(id),{method:'DELETE'});if(active()){setResult(old=>old?.id===id?null:old);await loadHistory();}}
   catch(e){if(active())setActionError(errorText(e));}
 }
 async function submit(e:FormEvent){
   e.preventDefault();if(submitFlight.current)return;
   if(!content.trim()){setScanMessage('Enter text or a URL to scan.');return;}
   submitFlight.current=true;setBusy(true);setResult(null);setScanMessage('Analyzing…');
   const payload={type:kind,content};const signature=JSON.stringify([background,payload]);
   if(pending.current?.signature!==signature)pending.current={signature,key:crypto.randomUUID()};
   const key=pending.current!.key;
   const options=jsonBody(payload);options.headers={'Content-Type':'application/json','Idempotency-Key':key};
   try{
     if(background){const job=await session.json<Job>('/api/jobs',options);if(active()){setScanMessage('Background scan accepted. Job ID: '+job.id);void loadJobs();}}
     else{const scan=await session.json<Scan>('/api/scans',options);if(active()){setResult(scan);setScanMessage('');void loadHistory();}}
     if(pending.current?.key===key)pending.current=null;
   }catch(e){if(active())setScanMessage(errorText(e));}
   finally{submitFlight.current=false;if(active())setBusy(false);}
 }
 async function logout(){
   setLogoutBusy(true);
   try{await session.json('/api/auth/logout',{method:'POST'});if(active())session.clear('Signed out.');}
   catch{if(active())session.clear('Local session cleared. Server logout was not confirmed.');}
 }
 function editInput(){pending.current=null;setScanMessage('');}
 const strong=records.filter(s=>high(s.level)).length;
 const pendingCount=jobs.filter(j=>j.state==='QUEUED'||j.state==='RUNNING').length;
 const historyProps={records,loading:historyLoading,error:historyError,onReload:()=>void loadHistory(),onView:(id:string)=>void openResult(id),onDelete:(id:string)=>void deleteResult(id)};
 return <div className="workspace"><aside className="sidebar"><nav aria-label="Workspace">{nav.map(item=><button key={item} type="button" aria-current={view===item?'page':undefined} className={view===item?'nav-active':''} onClick={()=>{setView(item);setActionError('');}}><Glyph name={item}/>{item}</button>)}</nav><div className="sidebar-note"><strong>Private by design</strong><p>Do not submit passwords or sensitive data. Scores are not proof of safety.</p></div><button type="button" className="secondary" disabled={logoutBusy} onClick={()=>void logout()}>Sign out</button></aside>
 <main id="main" className="dashboard"><header className="topbar"><div><div className="eyebrow">PERSONAL WORKSPACE</div><h1>{view}</h1></div><div className="identity"><span className="avatar">{(profile.fullName||profile.email).slice(0,1).toUpperCase()}</span><div><strong>{profile.fullName||'Local account'}</strong><small>{profile.email}</small></div></div></header>
 {actionError&&<p role="alert" className="notice">{actionError}</p>}
 {view==='Overview'&&<><section className="hero"><div><div className="eyebrow">CHECK BEFORE YOU TRUST</div><h2>Take a closer look.</h2><p>Inspect suspicious messages and links, understand the warning signs, and review your next steps.</p><button className="primary" onClick={()=>setView('New scan')}>Start a scan <span aria-hidden="true">›</span></button></div><div className="hero-mark"><Glyph name="shield"/></div></section><div className="metric-grid"><article className="card metric"><span>Recent assessments</span><strong>{historyLoading?'…':historyError?'—':records.length}</strong><small>Latest 20 records</small></article><article className="card metric"><span>Strong signals</span><strong>{historyLoading?'…':historyError?'—':strong}</strong><small>Among recent assessments</small></article><article className="card metric"><span>Pending jobs</span><strong>{jobsLoading&&!jobs.length?'…':jobError?'—':pendingCount}</strong><small>Latest 20 jobs</small></article></div><History {...historyProps} compact/></>}
 {view==='New scan'&&<><section className="card scanner"><div className="section-head"><div><div className="eyebrow">ANALYZE CONTENT</div><h2>New assessment</h2><p className="muted">Choose a detector or compare rule and model findings.</p></div></div><form onSubmit={submit}><fieldset disabled={busy}><div className="kind-grid" role="group" aria-label="Scan type">{kinds.map(([value,label])=><button type="button" key={value} aria-pressed={kind===value} className={'kind '+(kind===value?'selected':'')} onClick={()=>{setKind(value);editInput();}}><strong>{label}</strong><small>{value.endsWith('_RISK')?'Rules + ML':value==='SMS'||value==='URL_ML'?'Trained model':'Heuristics'}</small></button>)}</div><div className="field"><label htmlFor="scan-content">Suspicious content</label><textarea id="scan-content" rows={6} required maxLength={20000} value={content} onChange={e=>{setContent(e.target.value);editInput();}} placeholder="Paste text or a URL. Avoid private or sensitive information."/><span className="small muted counter">{content.length.toLocaleString()} / 20,000 characters</span></div><label className="check"><input type="checkbox" checked={background} onChange={e=>{setBackground(e.target.checked);editInput();}}/>Run as a background scan</label><p className="small muted">Background scans temporarily store encrypted content until completion or expiration. Backups may retain older encrypted pages.</p><button className="primary" type="submit">{busy?'Analyzing…':'Analyze'}</button></fieldset></form><p className="notice wrap" role="status">{scanMessage}</p></section>{result&&<Report scan={result}/>}</>}
 {view==='Scan history'&&<History {...historyProps}/>}
 {view==='Background jobs'&&<section className="card"><div className="section-head"><div><h2>Background jobs</h2><p className="small muted">Refreshes every 3 seconds while the tab is visible. Latest 20 jobs.</p></div><button className="secondary" disabled={jobsLoading} onClick={()=>void loadJobs()}>Refresh jobs</button></div>{jobError&&<p role="alert" className="notice">{jobError}</p>}{!jobs.length&&<div className="empty">{jobsLoading?'Loading jobs…':'No background jobs yet.'}</div>}{jobs.map(j=><article className="record" key={j.id}><div className="record-main"><strong>{kindLabel(j.type)}</strong><span className="small muted">{new Date(j.createdAt).toLocaleString()} · Attempts: {j.attempts}</span>{j.errorCode&&<span className="small wrap">{j.errorCode}</span>}</div><Status value={j.state}/>{j.state==='COMPLETED'&&<button className="secondary" onClick={()=>void openResult(j.id)}>View result</button>}</article>)}</section>}
 {view==='Relationship graph'&&<GraphPanel session={session} records={records}/>}
 {view==='Media inspection'&&<MediaPanel session={session}/>}
 {view==='Settings'&&<Settings profile={profile} onSave={async name=>{const updated=await session.json<Profile>('/api/auth/me',jsonBody({fullName:name},'PATCH'));if(active())setProfile(updated);}}/>}
 <footer>TrustShield AI · Local preview · Independent verification is always recommended.</footer></main></div>;
}
export default function Home(){
 const [profile,setProfile]=useState<Profile|null>(null),[notice,setNotice]=useState(''),[theme,setTheme]=useState<'light'|'dark'>('light');
 const [session]=useState(()=>new Session(message=>{setProfile(null);setNotice(message);}));
 useEffect(()=>{try{const saved=localStorage.getItem('trustshield-theme');setTheme(saved==='dark'||(saved===null&&matchMedia('(prefers-color-scheme: dark)').matches)?'dark':'light');}catch{}},[]);
 function toggle(){const next=theme==='dark'?'light':'dark';setTheme(next);try{localStorage.setItem('trustshield-theme',next);}catch{}}
 return <><Head><title>TrustShield AI | Check before you trust</title><meta name="description" content="Local digital safety workspace. Screen suspicious content and review independent detector findings."/></Head><div className={'app '+theme}><a className="skip" href="#main">Skip to content</a><div className="global-bar"><Brand/><button type="button" className="secondary theme-toggle" onClick={toggle} aria-label={'Switch to '+(theme==='dark'?'light':'dark')+' mode'}>{theme==='dark'?'☀ Light':'◐ Dark'} mode</button></div>{profile?<Dashboard key={profile.id} session={session} profile={profile} setProfile={setProfile}/>:<Auth session={session} notice={notice} onLogin={p=>{setNotice('');setProfile(p);}}/>}</div></>;
}
