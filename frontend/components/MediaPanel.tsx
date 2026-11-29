import {useRef,useState,type FormEvent} from 'react';
import {Session,errorText} from '../lib/api';
type Assessment={task:string;status:string;modelVersion:string|null;score:number|null};
type Report={format:string;method:string;authenticity:string;status:string;textCharacters:number;qrDetected:boolean;qrDecoded:boolean;width:number|null;height:number|null;pages:number|null;pagesSampled:number|null;durationSeconds:number|null;audioSampleSeconds:number|null;audioRms:number|null;audioClippedFraction:number|null;videoFramesSampled:number|null;evidence:string[];limitations:string[];authenticityAssessments:Assessment[]};
const MAX=8*1024*1024;
export function MediaPanel({session}:{session:Session}){
 const [file,setFile]=useState<File|null>(null),[consent,setConsent]=useState(false),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[report,setReport]=useState<Report|null>(null);
 const lock=useRef(false),input=useRef<HTMLInputElement>(null);
 async function submit(e:FormEvent){
   e.preventDefault();if(lock.current||!file||!consent)return;
   if(!file.size||file.size>MAX){setMessage('Choose a non-empty file of at most 8 MiB.');return;}
   lock.current=true;setBusy(true);setReport(null);setMessage('');
   try{
     const result=await session.json<Report>('/api/media/inspect',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});
     setReport(result);
     setFile(null);setConsent(false);if(input.current)input.current.value='';
   }catch(e){setMessage(errorText(e));}
   finally{lock.current=false;setBusy(false);}
 }
 function reset(){setReport(null);setFile(null);setConsent(false);setMessage('');if(input.current)input.current.value='';}
 return <><section className="card"><div className="eyebrow">MULTIMEDIA LAB</div><h2>Inspect a file</h2><p className="muted">Review document text, image OCR, QR codes, and sampled audio or video information. Experimental authenticity assessments are shown separately when a reviewed local model is active.</p>
 <form onSubmit={submit} className="graph-form"><fieldset disabled={busy}>
 <div className="field"><label htmlFor="media-file">Choose a file</label><input id="media-file" ref={input} type="file" accept=".pdf,.png,.jpg,.jpeg,.wav,.mp3,.mp4" required onChange={e=>{const selected=e.target.files?.[0]??null;setFile(selected);setConsent(false);setReport(null);setMessage(selected&&(!selected.size||selected.size>MAX)?'Choose a non-empty file of at most 8 MiB.':'');}}/><span className="small muted">PDF, PNG, JPEG, WAV, MP3, MP4 · 8 MiB maximum · audio/video up to 120 seconds.</span>{file&&<span className="small wrap">{file.name} · {file.size.toLocaleString()} bytes</span>}</div>
 <label className="check"><input type="checkbox" required checked={consent} onChange={e=>setConsent(e.target.checked)}/>I have permission to inspect this file. It contains no sensitive or private information.</label>
 <p className="small muted">Files are temporarily processed in memory and RAM-backed storage. Reports are not saved in scan history. No embedded links are opened.</p>
 <div className="graph-actions"><button type="submit" className="primary" disabled={!file||!consent||!file.size||file.size>MAX}>{busy?'Inspecting…':'Inspect file'}</button><button type="button" className="secondary" onClick={reset}>Clear</button></div>
 </fieldset></form><p role="status" className="notice">{message|| (busy?'Processing sampled content. Large files may take longer.':'')}</p></section>
 {report&&<section className="card report" aria-label="Media inspection report"><div className="section-head"><div><div className="eyebrow">INSPECTION REPORT</div><h2>{report.format} inspection</h2></div><span className="status warning">{report.status==='REVIEW'?'Review evidence':'Limited inspection'}</span></div>
 <div className="callout"><strong>Authenticity not assessed</strong><p>No overall authenticity verdict is produced. Experimental detector outputs below are not proof of authenticity or a malware scan.</p></div>
 <dl className="media-facts">{[
 ['Extracted text characters (bounded)',report.textCharacters],
 ['QR detected',report.qrDetected?'Yes':'Not detected in sample'],
 ['QR decoded',report.qrDecoded?'Yes':'No'],
 ['Sample image dimensions',report.width&&report.height?report.width+' × '+report.height:null],
 ['PDF pages',report.pages],['PDF pages sampled',report.pagesSampled],
 ['Duration (seconds)',report.durationSeconds],['Audio sampled (seconds)',report.audioSampleSeconds],
 ['Audio RMS (normalized)',report.audioRms],['Audio clipping fraction',report.audioClippedFraction],
 ['Video frames sampled',report.videoFramesSampled]
 ].filter(([,value])=>value!==null&&value!==undefined).map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
 <h3>Experimental authenticity detectors</h3>
 {report.authenticityAssessments?.length?<div className="detector-grid">{report.authenticityAssessments.map(a=><article className="detector" key={a.task}>
 <h3>{{image_generated:'Generated image',face_manipulation:'Image manipulation',synthetic_voice:'Synthetic voice',video_manipulation:'Video manipulation'}[a.task as 'image_generated'|'face_manipulation'|'synthetic_voice'|'video_manipulation']??a.task}</h3>
 <p className="small muted">{{MODEL_NOT_ACTIVE:'No reviewed model activated',UNAVAILABLE:'Detector unavailable',INCONCLUSIVE:'Inconclusive',MANIPULATION_SIGNALS:'Experimental manipulation signals',LIMITED_SIGNALS:'Limited experimental signals'}[a.status as 'MODEL_NOT_ACTIVE'|'UNAVAILABLE'|'INCONCLUSIVE'|'MANIPULATION_SIGNALS'|'LIMITED_SIGNALS']??a.status}</p>
 {a.score!==null&&<p>Uncalibrated model score: {a.score.toFixed(3)}</p>}
 {a.modelVersion&&<p className="small muted wrap">Version: {a.modelVersion}</p>}
 <p className="small muted">Research baseline only; limited sampling and dataset coverage. Low scores do not establish authenticity.</p></article>)}</div>:<p className="small muted">No applicable authenticity detector for this file type.</p>}
 <h3>Observed warning signs</h3>{report.evidence.length?<ul className="evidence">{report.evidence.map((s,i)=><li key={i}>{s}</li>)}</ul>:<p>No configured text or QR warning signs were found in the sample. This does not mean the file is safe.</p>}
 <h3>Inspection limits</h3><ul className="evidence">{report.limitations.map((s,i)=><li key={i}>{s}</li>)}</ul><p className="small muted">Method: {report.method} · Unsaved local report</p></section>}</>;
}
