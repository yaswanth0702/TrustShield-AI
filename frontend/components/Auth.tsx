import {useEffect,useState,useRef,type FormEvent} from 'react';
import {decode,errorText,HttpError,publicPost,validPassword,type Profile,Session} from '../lib/api';

type Mode='login'|'register'|'verify'|'reset';
type Credentials={email:string;password:string};
function Password({id,label,value,setValue,create=false}:{id:string;label:string;value:string;setValue:(s:string)=>void;create?:boolean}){
  const [show,setShow]=useState(false);
  return <div className="field"><label htmlFor={id}>{label}</label><div className="password"><input id={id} type={show?'text':'password'} value={value} onChange={e=>setValue(e.target.value)} required minLength={create?12:undefined} maxLength={72} autoComplete={create?'new-password':'current-password'}/><button type="button" className="quiet" aria-label={(show?'Hide ':'Show ')+label.toLowerCase()} aria-pressed={show} onClick={()=>setShow(!show)}>{show?'Hide':'Show'}</button></div></div>;
}
export function Auth({session,onLogin,notice}:{session:Session;onLogin:(profile:Profile)=>void;notice:string}){
  const [mode,setMode]=useState<Mode>('login'),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[confirm,setConfirm]=useState(''),[name,setName]=useState(''),[terms,setTerms]=useState(false),[code,setCode]=useState(''),[mail,setMail]=useState<boolean|null>(null),[message,setMessage]=useState(notice),[busy,setBusy]=useState(false);
  const lock=useRef(false);
  useEffect(()=>{let live=true;fetch('/api/auth/options',{cache:'no-store'}).then(r=>decode<{emailEnabled:boolean}>(r)).then(v=>{if(live)setMail(v.emailEnabled);}).catch(()=>{});return()=>{live=false;};},[]);
  useEffect(()=>{setMessage(notice);},[notice]);
  function switchMode(next:Mode){setMode(next);setPassword('');setConfirm('');setCode('');setMessage('');setTerms(false);}
  async function run(work:()=>Promise<void>){if(lock.current)return;lock.current=true;setBusy(true);setMessage('');try{await work();}catch(e){setMessage(errorText(e));}finally{lock.current=false;setBusy(false);}}
  async function send(purpose:'VERIFY'|'RESET'){
    await decode(await publicPost('/api/auth/code',{email:email.trim(),purpose}));
    setMessage('If eligible, a code has been requested. Check your mailbox.');
  }
  async function login(credentials:Credentials){
    const response=await publicPost('/api/auth/login',credentials);
    if(response.status===403){
      try{await decode(response);}catch(e){if(e instanceof HttpError&&e.code==='EMAIL_VERIFICATION_REQUIRED'){
        setMail(true);switchMode('verify');await decode(await publicPost('/api/auth/code',{email:credentials.email,purpose:'VERIFY'}));setMessage('Enter the code from your mailbox and your password.');return;
      }throw e;}
    }
    const tokens=await decode<{accessToken:string;refreshToken:string}>(response);
    session.begin(tokens);
    try{onLogin(await session.json<Profile>('/api/auth/me'));}
    catch(e){try{await session.request('/api/auth/logout',{method:'POST'});}catch{}session.clear('Unable to load account. Sign in again.');throw e;}
  }
  function submit(e:FormEvent){e.preventDefault();void run(async()=>{
    const credentials={email:email.trim(),password};
    if(mode==='register'){
      if(!validPassword(password)||password!==confirm)throw Error('Use matching passwords of at least 12 characters and at most 72 UTF-8 bytes.');
      const response=await publicPost('/api/auth/register',{...credentials,fullName:name.trim(),confirmPassword:confirm,acceptTerms:terms});
      if(response.status===201){await login(credentials);return;}
      await decode(response);throw Error('Unexpected registration response.');
    }else if(mode==='verify'){
      const response=await publicPost('/api/auth/verify',{...credentials,code});await decode(response);await login(credentials);
    }else if(mode==='reset'){
      if(!validPassword(password)||password!==confirm)throw Error('Use matching passwords that meet the length requirements.');
      await decode(await publicPost('/api/auth/reset',{...credentials,code}));switchMode('login');setMessage('Password changed. Sign in with your new password.');
    }else await login(credentials);
  });}
  const title={login:'Welcome back',register:'Create your account',verify:'Verify your email',reset:'Reset your password'}[mode];
  return <main id="main" className="auth-layout">
    <section className="auth-story"><div className="eyebrow">YOUR DIGITAL SAFETY WORKSPACE</div><h1>Check before<br/>you trust.</h1><p>Screen suspicious messages and links, compare detector findings, and make more informed decisions.</p><div className="feature-stack"><div><strong>01 / Inspect</strong><span>Analyze text, SMS and URLs without visiting the destination.</span></div><div><strong>02 / Understand</strong><span>See separate model scores, rule evidence and limitations.</span></div><div><strong>03 / Review</strong><span>Keep your own scan history and track background jobs.</span></div></div><p className="small">Local preview. A low score does not mean safe. Do not submit sensitive data.</p></section>
    <section className="auth-card card"><div className="tabs" aria-label="Account access"><button className={mode==='login'?'selected':''} type="button" disabled={busy} onClick={()=>switchMode('login')}>Sign in</button><button className={mode==='register'?'selected':''} type="button" disabled={busy} onClick={()=>switchMode('register')}>Create account</button></div><h2>{title}</h2><p className="muted">{mode==='login'?'Sign in to your personal workspace.':mode==='register'?'Create a local test account with your own credentials.':mode==='verify'?'Use the eight-digit code sent to your email.':'Request a code and choose a new password.'}</p>
    <form onSubmit={submit} key={mode}><fieldset disabled={busy}>
      {mode==='register'&&<div className="field"><label htmlFor="name">Full name</label><input id="name" value={name} onChange={e=>setName(e.target.value)} required maxLength={100} autoComplete="name"/></div>}
      <div className="field"><label htmlFor="email">Email address</label><input id="email" type="email" value={email} onChange={e=>setEmail(e.target.value)} required maxLength={320} autoComplete="email"/></div>
      {(mode==='verify'||mode==='reset')&&<><button type="button" className="secondary" disabled={!email.includes('@')} onClick={()=>void run(()=>send(mode==='verify'?'VERIFY':'RESET'))}>Send code</button><div className="field"><label htmlFor="code">8-digit code</label><input id="code" value={code} onChange={e=>setCode(e.target.value)} required inputMode="numeric" pattern="[0-9]{8}" maxLength={8} autoComplete="one-time-code"/></div></>}
      <Password id="password" label={mode==='reset'?'New password':'Password'} value={password} setValue={setPassword} create={mode==='register'||mode==='reset'}/>
      {(mode==='register'||mode==='reset')&&<><meter min={0} max={4} value={validPassword(password)?Math.min(4,1+Number(password.length>=16)+Number(/\d/.test(password))+Number(/[^a-zA-Z0-9]/.test(password))):0} aria-label="Password guidance"/><p className="small muted">At least 12 characters; maximum 72 UTF-8 bytes. Use a unique passphrase.</p><Password id="confirm" label="Confirm password" value={confirm} setValue={setConfirm} create/></>}
      {mode==='register'&&<><label className="check"><input type="checkbox" checked={terms} onChange={e=>setTerms(e.target.checked)} required/>I accept the local preview terms and privacy notice.</label><details><summary>Read terms and privacy notice</summary><p className="small">Use test or non-sensitive data only. Scores are unverified risk indicators, not proof of safety or fraud. We store your name, email, hashed password, session records and scan results/evidence in local PostgreSQL. Synchronous raw input is not intentionally persisted. Media inspection processes files in memory and temporary RAM-backed storage; immediate reports are not saved to your account. Optional background media jobs retain encrypted inputs until terminal or expiry and retain reports for up to 24 hours; deletion and expiry do not erase historical backups. Optional experimental local authenticity classifiers do not verify whether media is genuine. Background input is temporarily encrypted and cleared when terminal; backups and logs may retain older encrypted pages. Optional reviewed graph links store owner-scoped fingerprints of identifiers, linked scan IDs and review timestamps. Removing links or deleting a scan removes active associations and queues derived graph cleanup. Older backups and logs may retain data. Scan deletion retains minimal retry tombstones. Do not submit real credentials, financial or sensitive content. This is not a public production privacy policy.</p></details></>}
      <button className="primary full" type="submit">{busy?'Please wait…':{login:'Sign in',register:'Create account',verify:'Verify email',reset:'Reset password'}[mode]}</button>
    </fieldset></form>
    {mode==='login'&&mail===true&&<button className="quiet" disabled={busy} onClick={()=>switchMode('reset')}>Forgot password?</button>}
    <p className="small muted">{mail===null?'Email settings unavailable or loading.':mail?'Email verification required.':'Local accounts do not require email verification. Password recovery is unavailable until email is configured.'} Google sign-in is not configured.</p>
    <p role="status" className="notice">{message}</p></section>
  </main>;
}
