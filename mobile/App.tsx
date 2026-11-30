import React,{useRef,useState} from 'react';
import {ActivityIndicator,Alert,KeyboardAvoidingView,Platform,Pressable,ScrollView,StyleSheet,Switch,Text,TextInput,View} from 'react-native';
import {SafeAreaProvider,SafeAreaView} from 'react-native-safe-area-context';
import * as Picker from 'expo-document-picker';
import {File,Paths} from 'expo-file-system';
import {randomUUID} from 'expo-crypto';
import {Client,KINDS,localOrigin,message,validateMedia, type Kind,type Scan,type Job,type Profile,type MediaJob,type MediaReport} from './src/api';

const color={navy:'#102c40',teal:'#116c6e',ink:'#17364a',muted:'#486272',line:'#d7e2e7',paper:'#fff',bg:'#eef4f5'};
type Tab='Scan'|'Media'|'History'|'Profile';
type Chosen={name:string;size:number;file:File;key:string};
function Button({title,onPress,disabled=false,secondary=false}:{title:string;onPress:()=>void;disabled?:boolean;secondary?:boolean}){
  return <Pressable accessibilityRole="button" accessibilityState={{disabled}} disabled={disabled} onPress={onPress} style={[s.button,secondary&&s.secondary,disabled&&s.disabled]}><Text style={[s.buttonText,secondary&&{color:color.navy}]}>{title}</Text></Pressable>;
}
function Field({label,value,onChange,secret=false,multi=false,email=false,disabled=false,maxLength=320}:{label:string;value:string;onChange:(v:string)=>void;secret?:boolean;multi?:boolean;email?:boolean;disabled?:boolean;maxLength?:number}){
  return <View style={{gap:6}}><Text style={s.label}>{label}</Text><TextInput accessibilityLabel={label} style={[s.input,multi&&{minHeight:130,textAlignVertical:'top'}]} value={value} onChangeText={onChange} editable={!disabled} secureTextEntry={secret} multiline={multi} keyboardType={email?'email-address':'default'} autoCapitalize={email||secret?'none':'sentences'} autoCorrect={!secret&&!email&&!multi} maxLength={maxLength}/></View>;
}
function Notice({children}:{children:React.ReactNode}){return <View style={s.notice}><Text style={s.body}>{children}</Text></View>;}
function ScanResult({item}:{item:Scan}){
  return <View style={s.card}><Text style={s.heading}>{item.level.replaceAll('_',' ')}</Text><Text style={s.small}>{item.type} · {item.method}</Text>{item.score!==null&&<Text style={s.body}>Detector score: {item.score}/100 (not fraud probability)</Text>}
    {item.riskReport&&<><Text style={s.body}>Combined status: {item.riskReport.status}{item.riskReport.disagreement?' · Detectors disagree':''}</Text>{item.riskReport.components.map(c=><View key={c.detector} style={s.section}><Text style={s.label}>{c.detector}: {c.status}</Text><Text style={s.small}>{c.score===null?'No score':c.score+'/100'} · {c.scoreKind} · {c.method??'Unknown version'}</Text>{c.evidence.map((e,i)=><Text key={i} style={s.body}>• {e}</Text>)}</View>)}{item.riskReport.guidance.map((g,i)=><Text key={i} style={s.body}>{g}</Text>)}</>}
    {!item.riskReport&&item.evidence.map((e,i)=><Text key={i} style={s.body}>• {e}</Text>)}<Text style={s.small}>Low signals do not establish safety. Verify independently.</Text></View>;
}
function MediaResult({report:r}:{report:MediaReport}){
  return <View style={s.section}><Text style={s.label}>{r.format} · {r.status}</Text><Text style={s.body}>Authenticity: {r.authenticity.replaceAll('_',' ')}. Inspection does not establish that media is genuine.</Text><Text style={s.small}>Text characters: {r.textCharacters} · QR detected: {r.qrDetected?'Yes':'No'}</Text>{r.evidence.map((e,i)=><Text style={s.body} key={'e'+i}>• {e}</Text>)}{r.limitations.map((e,i)=><Text style={s.small} key={'l'+i}>{e}</Text>)}{r.authenticityAssessments.map(a=><Text key={a.task} style={s.small}>{a.task}: {a.status}{a.score!==null?' · research score '+a.score:''}</Text>)}</View>;
}
function cleanup(chosen:Chosen|null){
  if(!chosen)return;
  // Only delete the picker-created cache copy, never the source document.
  if(chosen.file.uri.startsWith(Paths.cache.uri.replace(/\/?$/,'/')))try{if(chosen.file.exists)chosen.file.delete();}catch{}
}
function Workspace(){
  const client=useRef<Client|null>(null);
  if(!client.current&&__DEV__&&['ios','android'].includes(Platform.OS))client.current=new Client(localOrigin(Platform.OS,__DEV__));
  const api=client.current;
  const locked=useRef(false),key=useRef<string|null>(null);
  const selectedRef=useRef<Chosen|null>(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[info,setInfo]=useState('');
  const [profile,setProfile]=useState<Profile|null>(null),[register,setRegister]=useState(false),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[confirm,setConfirm]=useState(''),[name,setName]=useState(''),[terms,setTerms]=useState(false);
  const [tab,setTab]=useState<Tab>('Scan'),[kind,setKind]=useState<Kind>('SMS_RISK'),[content,setContent]=useState(''),[background,setBackground]=useState(false),[result,setResult]=useState<Scan|null>(null);
  const [history,setHistory]=useState<Scan[]>([]),[jobs,setJobs]=useState<Job[]>([]),[media,setMedia]=useState<MediaJob[]>([]),[chosen,setChosen]=useState<Chosen|null>(null),[mediaConsent,setMediaConsent]=useState(false),[openScan,setOpenScan]=useState<Scan|null>(null);
  const select=(next:Chosen|null)=>{cleanup(selectedRef.current);selectedRef.current=next;setChosen(next);setMediaConsent(false);};
  function clearUser(){
    setProfile(null);setHistory([]);setJobs([]);setMedia([]);setResult(null);setOpenScan(null);setContent('');setEmail('');setPassword('');setConfirm('');setName('');setTerms(false);setRegister(false);setBackground(false);setKind('SMS_RISK');key.current=null;select(null);setTab('Scan');
  }
  async function run(fn:()=>Promise<void>){
    if(locked.current||!api)return;
    locked.current=true;setBusy(true);setError('');setInfo('');
    try{await fn();}
    catch(e){setError(message(e));if(!api.active()&&profile)clearUser();}
    finally{locked.current=false;setBusy(false);}
  }
  async function refreshHistory(){if(!api)return;const [h,j,m]=await Promise.all([api.scans(),api.jobs(),api.mediaJobs()]);setHistory(h);setJobs(j);setMedia(m);}
  function editContent(v:string){setContent(v);key.current=null;setResult(null);}
  function changeKind(v:Kind){setKind(v);key.current=null;setResult(null);}
  function changeBackground(v:boolean){setBackground(v);key.current=null;setResult(null);}
  function askDelete(title:string,fn:()=>Promise<void>){Alert.alert(title,'This removes the selected stored result or media job.',['Cancel','Delete'].map((t,i)=>({text:t,style:i===0?'cancel' as const:'destructive' as const,onPress:i===1?()=>void run(fn):undefined}))); }
  if(!api)return <Notice>Development simulator only. Production connections are not configured.</Notice>;
  return <SafeAreaView style={s.safe}><KeyboardAvoidingView style={{flex:1}} behavior={Platform.OS==='ios'?'padding':undefined}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={s.container}>
    <View style={{gap:3}}><Text style={s.brand}>TRUSTSHIELD AI</Text><Text style={s.small}>LOCAL MOBILE PREVIEW</Text><Text style={s.title}>Check before you trust.</Text></View>
    {error!==''&&<Text accessibilityRole="alert" style={s.error}>{error}</Text>}{info!==''&&<Notice>{info}</Notice>}{busy&&<ActivityIndicator accessibilityLabel="Working" color={color.teal}/>}
    {!profile?<View style={s.card}><Text style={s.heading}>{register?'Create account':'Sign in'}</Text><Notice>Use disposable test credentials. Email ownership is not verified in default local mode. No real personal data.</Notice>
      {register&&<Field label="Full name" value={name} onChange={setName} disabled={busy} maxLength={100}/>}
      <Field label="Email" value={email} onChange={setEmail} email disabled={busy}/><Field label="Password (12+ characters)" value={password} onChange={setPassword} secret disabled={busy} maxLength={72}/>
      {register&&<><Field label="Confirm password" value={confirm} onChange={setConfirm} secret disabled={busy} maxLength={72}/><View style={s.row}><Switch accessibilityLabel="Accept local preview terms" value={terms} onValueChange={setTerms} disabled={busy}/><Text style={s.flexText}>I accept local testing terms and will use only non-sensitive test data.</Text></View></>}
      <Button title={register?'Create account':'Sign in'} disabled={busy} onPress={()=>void run(async()=>{
        if(register){await api.register(email,password,name,confirm,terms);setRegister(false);setInfo('Account created. Sign in using your test password.');setPassword('');setConfirm('');return;}
        const p=await api.login(email,password);setProfile(p);setName(p.fullName??'');setPassword('');setConfirm('');setEmail('');setTerms(false);
      })}/>
      <Button secondary title={register?'Back to sign in':'Create account'} disabled={busy} onPress={()=>{setRegister(!register);setError('');setPassword('');setConfirm('');setTerms(false);}}/>
    </View>:<>
      <View style={s.nav}>{(['Scan','Media','History','Profile'] as Tab[]).map(t=><Pressable key={t} accessibilityRole="tab" accessibilityState={{selected:tab===t,disabled:busy}} disabled={busy} style={[s.tab,tab===t&&s.activeTab]} onPress={()=>{setTab(t);setError('');setInfo('');if(t==='History')void run(refreshHistory);}}><Text style={[s.label,tab===t&&{color:'#fff'}]}>{t}</Text></Pressable>)}</View>
      {tab==='Scan'&&<View style={s.card}><Text style={s.heading}>Screen suspicious content</Text><Notice>Paste only test content. URLs are analyzed without visiting them. Scores are warning signals, not proof of fraud.</Notice>
        <View style={s.nav}>{KINDS.map(([k,l])=><Pressable key={k} accessibilityRole="button" accessibilityState={{selected:kind===k,disabled:busy}} disabled={busy} onPress={()=>changeKind(k)} style={[s.chip,kind===k&&s.activeTab]}><Text style={[s.small,kind===k&&{color:'#fff'}]}>{l}</Text></Pressable>)}</View>
        <Field label="Suspicious text or URL" value={content} onChange={editContent} multi disabled={busy} maxLength={20000}/>
        <View style={s.row}><Switch accessibilityLabel="Background scan" value={background} onValueChange={changeBackground} disabled={busy}/><Text style={s.flexText}>Background scan (temporary encrypted input storage)</Text></View>
        <Button title="Analyze" disabled={busy||!content.trim()} onPress={()=>void run(async()=>{
          key.current??=randomUUID();const r=await api.submitScan(kind,content,background,key.current);
          if('state' in r){setInfo('Job accepted. Check History to view progress.');setTab('History');setJobs(old=>[r,...old.filter(j=>j.id!==r.id)]);}
          else setResult(r);
          setContent('');key.current=null;
        })}/>{result&&<ScanResult item={result}/>}
      </View>}
      {tab==='Media'&&<View style={s.card}><Text style={s.heading}>Inspect a file</Text><Notice>PDF, PNG, JPEG, WAV, MP3 or MP4, up to 8 MiB. OCR, QR and file inspection only; image, video and voice authenticity models are deferred.</Notice>
        <Button title="Choose file" disabled={busy} onPress={()=>void run(async()=>{
          const picked=await Picker.getDocumentAsync({type:['application/pdf','image/png','image/jpeg','audio/wav','audio/x-wav','audio/mpeg','video/mp4'],multiple:false,copyToCacheDirectory:true});
          if(picked.canceled)return;
          const a=picked.assets[0],file=new File(a.uri),next={name:a.name,size:file.size,file,key:randomUUID()};
          try{validateMedia(next.name,next.size);}catch(e){cleanup(next);throw e;}
          select(next);
        })}/>
        {chosen&&<><Text style={s.body}>{chosen.name} · {Math.ceil(chosen.size/1024)} KiB</Text><Button title="Remove file" secondary disabled={busy} onPress={()=>select(null)}/><View style={s.row}><Switch accessibilityLabel="Consent to encrypted upload" value={mediaConsent} onValueChange={setMediaConsent} disabled={busy}/><Text style={s.flexText}>I consent to temporary encrypted upload and saved inspection report.</Text></View><Button title="Submit background inspection" disabled={busy||!mediaConsent} onPress={()=>void run(async()=>{
          validateMedia(chosen.name,chosen.file.size);const bytes=await chosen.file.arrayBuffer();
          try{const r=await api.submitMedia(bytes,chosen.key);setMedia(old=>[r,...old.filter(m=>m.id!==r.id)]);select(null);setTab('History');setInfo('Inspection accepted. Refresh History to check its status.');}
          finally{new Uint8Array(bytes).fill(0);}
        })}/></>}
      </View>}
      {tab==='History'&&<><Button title="Refresh scans and jobs" disabled={busy} onPress={()=>void run(refreshHistory)}/><View style={s.card}><Text style={s.heading}>Recent scans</Text>{history.length===0&&<Text style={s.small}>No results loaded.</Text>}{history.map(h=><View key={h.id} style={s.section}><Text style={s.label}>{h.type} · {h.level}</Text><Text style={s.small}>{h.createdAt}</Text><Button secondary title="View assessment" disabled={busy} onPress={()=>setOpenScan(h)}/><Button secondary title="Delete assessment" disabled={busy} onPress={()=>askDelete('Delete scan?',async()=>{await api.deleteScan(h.id);setHistory(old=>old.filter(x=>x.id!==h.id));if(openScan?.id===h.id)setOpenScan(null);if(result?.id===h.id)setResult(null);})}/></View>)}{openScan&&<><ScanResult item={openScan}/><Button secondary title="Close assessment" onPress={()=>setOpenScan(null)} disabled={busy}/></>}</View>
        <View style={s.card}><Text style={s.heading}>Background text jobs</Text>{jobs.length===0&&<Text style={s.small}>No jobs loaded.</Text>}{jobs.map(j=><View key={j.id} style={s.section}><Text style={s.label}>{j.type} · {j.state}</Text><Text style={s.small}>Attempts: {j.attempts}{j.errorCode?' · '+j.errorCode:''}</Text>{j.state==='COMPLETED'&&<Button secondary title="View completed scan" disabled={busy} onPress={()=>void run(async()=>setOpenScan(await api.scan(j.id)))}/>}</View>)}</View>
        <View style={s.card}><Text style={s.heading}>Media jobs</Text>{media.length===0&&<Text style={s.small}>No media jobs loaded.</Text>}{media.map(m=><View key={m.id} style={s.section}><Text style={s.label}>{m.state} · {m.attempts} attempts</Text><Text style={s.small}>{m.createdAt}{m.errorCode?' · '+m.errorCode:''}</Text>{m.report&&<MediaResult report={m.report}/>}<Button secondary title="Refresh job" disabled={busy} onPress={()=>void run(async()=>{const r=await api.mediaJob(m.id);setMedia(old=>old.map(x=>x.id===r.id?r:x));})}/><Button secondary title="Cancel or delete job" disabled={busy} onPress={()=>askDelete('Remove media job?',async()=>{await api.deleteMedia(m.id);setMedia(old=>old.filter(x=>x.id!==m.id));})}/></View>)}</View></>}
      {tab==='Profile'&&<View style={s.card}><Text style={s.heading}>Your account</Text><Text style={s.body}>{profile.email}</Text><Text style={s.small}>{profile.role} · {profile.emailVerified?'Email verified':'Email not verified'}</Text><Field label="Display name" value={name} onChange={setName} maxLength={100} disabled={busy}/><Button title="Save profile" disabled={busy} onPress={()=>void run(async()=>{setProfile(await api.updateName(name));setInfo('Profile updated.');})}/><Notice>Sessions and unsent content are kept in memory only. Sign in again after closing the app. This preview is not for public use.</Notice><Button secondary title="Sign out" disabled={busy} onPress={()=>void run(async()=>{try{await api.logout();setInfo('Signed out.');}catch{setInfo('Signed out locally. Server revocation could not be confirmed.');}finally{clearUser();}})}/></View>}
    </>}
  </ScrollView></KeyboardAvoidingView></SafeAreaView>;
}
export default function App(){return <SafeAreaProvider><Workspace/></SafeAreaProvider>;}
const s=StyleSheet.create({
 safe:{flex:1,backgroundColor:color.bg},container:{padding:20,paddingBottom:42,gap:16},brand:{fontSize:16,letterSpacing:2,fontWeight:'800',color:color.teal},title:{fontSize:30,fontWeight:'800',color:color.navy},heading:{fontSize:21,fontWeight:'700',color:color.navy},label:{fontSize:15,fontWeight:'700',color:color.ink},small:{fontSize:13,color:color.muted,lineHeight:19},body:{fontSize:15,color:color.ink,lineHeight:22},flexText:{flex:1,fontSize:14,color:color.ink,lineHeight:20},card:{backgroundColor:color.paper,borderColor:color.line,borderWidth:1,borderRadius:18,padding:16,gap:12},section:{borderTopColor:color.line,borderTopWidth:1,paddingTop:12,gap:8},notice:{backgroundColor:'#e8f1f1',borderRadius:10,padding:12},error:{color:'#942c24',backgroundColor:'#fff0ed',padding:12,borderRadius:10,fontSize:15},input:{borderColor:'#9eb4bf',borderWidth:1,borderRadius:9,minHeight:48,padding:12,fontSize:16,color:color.ink,backgroundColor:'#fff'},button:{backgroundColor:color.teal,borderRadius:10,minHeight:48,alignItems:'center',justifyContent:'center',padding:12},buttonText:{fontSize:15,fontWeight:'700',color:'#fff'},secondary:{backgroundColor:'#e5edf0'},disabled:{opacity:.5},row:{flexDirection:'row',alignItems:'center',gap:10},nav:{flexDirection:'row',flexWrap:'wrap',gap:8},tab:{flexGrow:1,paddingVertical:13,paddingHorizontal:10,borderRadius:9,alignItems:'center',backgroundColor:'#dce8eb'},chip:{paddingHorizontal:12,paddingVertical:12,borderRadius:9,backgroundColor:'#e6eff0'},activeTab:{backgroundColor:color.teal}
});
