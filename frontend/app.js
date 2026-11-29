const $ = id => document.getElementById(id);
const auth = $('auth');
const scan = $('scan');
let tokens = null;
let refreshFlight = null;
let generation = 0;
let pendingKey = null;
let pendingBody = null;
let emailEnabled = false;
let authBusy = false;
let jobTimer = null;
let jobsFlight = false;

function clearSession(message = '') {
  generation++;
  tokens = null;
  refreshFlight = null;
  pendingKey = pendingBody = null;
  $('app-panel').hidden = true;
  $('auth-panel').hidden = false;
  $('profile').textContent = '';
  $('history').replaceChildren();
  $('jobs').replaceChildren();
  if(jobTimer!==null)clearTimeout(jobTimer);
  jobTimer=null;jobsFlight=false;
  $('result').textContent = '';
  $('result').hidden = true;
  $('content').value = '';
  for(const id of ['auth','registration','verification','reset-form','profile-form']) $(id).reset();
  $('profile-panel').open=false;
  $('profile-message').textContent='';
  mode('login');
  $('auth-message').textContent = message;
}

async function publicPost(path, data) {
  return fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data), cache:'no-store'});
}
async function refresh() {
  if (!tokens) return false;
  if (refreshFlight) return refreshFlight;
  const current = generation;
  const old = tokens.refreshToken;
  refreshFlight = (async () => {
    try {
      const res = await publicPost('/api/auth/refresh',{refreshToken:old});
      if (!res.ok) throw Error('Session expired');
      const next = await res.json();
      if (current !== generation) return false;
      tokens = next;
      return true;
    } catch {
      if (current === generation) clearSession('Session expired. Sign in again.');
      return false;
    } finally {
      if (current === generation) refreshFlight = null;
    }
  })();
  return refreshFlight;
}
async function api(path, options = {}, retry = true) {
  if (!tokens) throw Error('Sign in required');
  const current = generation;
  const used = tokens.accessToken;
  const response = await fetch(path, {...options, cache:'no-store',
    headers:{...options.headers, Authorization:'Bearer '+used}});
  if (current !== generation) throw Error('Session changed');
  if (response.status === 401 && retry) {
    if ((tokens && tokens.accessToken !== used) || await refresh()) {
      if (current === generation) return api(path,options,false);
    }
  }
  if (current === generation && response.status === 401) clearSession('Session expired. Sign in again.');
  return response;
}
function mode(name) {
  for(const panel of ['login','register','verify','reset']) $(panel+'-panel').hidden=panel!==name;
  $('tab-login').setAttribute('aria-pressed',String(name==='login'));
  $('tab-register').setAttribute('aria-pressed',String(name==='register'));
  $('auth-message').textContent='';
}
function message(text){$('auth-message').textContent=text;}
function validPassword(value){return [...value].length>=12 && new TextEncoder().encode(value).length<=72 && !value.includes('\u0000');}
function matching(password,confirm){return validPassword(password)&&password===confirm;}
function renderProfile(profile){
  $('profile').textContent=(profile.fullName?profile.fullName+' · ':'')+profile.email+' · '+profile.role;
  $('profile-name').value=profile.fullName||'';
  $('profile-status').textContent=profile.emailVerified?'Email verified':'Email not verified in local preview';
}
async function guarded(button,work){
  if(authBusy)return;
  authBusy=true;button.disabled=true;
  try{await work();}catch(error){message(error.message||'Request failed. Try again.');}
  finally{authBusy=false;button.disabled=false;}
}
async function readOptions(){
  try{
    const res=await fetch('/api/auth/options',{cache:'no-store'});
    if(!res.ok)throw Error();
    emailEnabled=(await res.json()).emailEnabled===true;
    $('mail-note').textContent=emailEnabled?'Email verification is required.':'Email delivery is not configured. Local accounts can sign in without verification.';
  }catch{$('mail-note').textContent='Could not check email settings. Refresh if needed.';}
  $('forgot').hidden=!emailEnabled;
}
async function sendCode(email,purpose){
  const res=await publicPost('/api/auth/code',{email,purpose});
  if(!res.ok)throw Error(res.status===429?'Too many requests. Try again later.':'Email service is unavailable.');
  message('If eligible, a code has been requested. Check your mailbox.');
}
async function login(credentials){
  const res=await publicPost('/api/auth/login',credentials);
  if(res.status===403){
    mode('verify');$('verify-email').value=credentials.email;
    $('verify-password').value='';
    emailEnabled=true;
    await sendCode(credentials.email,'VERIFY');
    return;
  }
  if(!res.ok)throw Error(res.status===429?'Too many attempts. Try again later.':'Sign-in failed. Check your credentials.');
  generation++;tokens=await res.json();
  const me=await api('/api/auth/me');
  if(!me.ok){clearSession('Unable to load account');return;}
  renderProfile(await me.json());
  $('auth-panel').hidden=true;$('app-panel').hidden=false;
  for(const id of ['auth','registration','verification','reset-form'])$(id).reset();
  await loadHistory();
  await loadJobs();
}
$('tab-login').addEventListener('click',()=>{if(!authBusy)mode('login');});
$('tab-register').addEventListener('click',()=>{if(!authBusy)mode('register');});
document.querySelectorAll('[data-toggle]').forEach(button=>button.addEventListener('click',()=>{
  const field=$(button.dataset.toggle),show=field.type==='password';
  field.type=show?'text':'password';
  button.textContent=show?'Hide password':'Show password';
  button.setAttribute('aria-pressed',String(show));
}));
$('register-password').addEventListener('input',()=>{
  const value=$('register-password').value;
  $('strength').value=validPassword(value)?Math.min(4,1+Number([...value].length>=16)+Number(/[0-9]/.test(value))+Number(/[^a-zA-Z0-9]/.test(value))):0;
  $('strength-label').textContent=validPassword(value)?'Length requirement met. Use a unique passphrase; this is not a security guarantee.':'Use at least 12 characters and no more than 72 UTF-8 bytes.';
});
auth.addEventListener('submit',e=>{e.preventDefault();guarded($('login'),()=>login({email:$('email').value.trim(),password:$('password').value}));});
$('registration').addEventListener('submit',e=>{
  e.preventDefault();guarded($('register'),async()=>{
    const data={email:$('register-email').value.trim(),password:$('register-password').value,
      confirmPassword:$('confirm-password').value,fullName:$('full-name').value.trim(),acceptTerms:$('terms').checked};
    if(!matching(data.password,data.confirmPassword))throw Error('Passwords must match and meet the length requirements.');
    const res=await publicPost('/api/auth/register',data);
    if(!res.ok)throw Error(res.status===409?'Account cannot be registered. Try signing in.':res.status===429?'Too many attempts. Try again later.':'Check your account details.');
    $('registration').reset();
    await login({email:data.email,password:data.password});
  });
});
$('forgot').addEventListener('click',()=>{if(!authBusy){const email=$('email').value;mode('reset');$('reset-email').value=email;}});
$('resend').addEventListener('click',()=>{if($('verify-email').reportValidity())guarded($('resend'),()=>sendCode($('verify-email').value.trim(),'VERIFY'));});
$('reset-send').addEventListener('click',()=>{if($('reset-email').reportValidity())guarded($('reset-send'),()=>sendCode($('reset-email').value.trim(),'RESET'));});
$('verification').addEventListener('submit',e=>{e.preventDefault();guarded($('verify-submit'),async()=>{
  const credentials={email:$('verify-email').value.trim(),password:$('verify-password').value};
  const res=await publicPost('/api/auth/verify',{...credentials,code:$('verify-code').value});
  if(!res.ok)throw Error('Verification failed. Check code and password, or request a new code.');
  $('verification').reset();await login(credentials);
});});
$('reset-form').addEventListener('submit',e=>{e.preventDefault();guarded($('reset-submit'),async()=>{
  const password=$('reset-password').value,email=$('reset-email').value.trim();
  if(!matching(password,$('reset-confirm').value))throw Error('Passwords must match and meet the length requirements.');
  const res=await publicPost('/api/auth/reset',{email,password,code:$('reset-code').value});
  if(!res.ok)throw Error('Reset failed. Check your code or request a new one.');
  $('reset-form').reset();mode('login');$('email').value=email;message('Password changed. Sign in with your new password.');
});});
$('profile-form').addEventListener('submit',async e=>{
  e.preventDefault();const current=generation;const button=$('save-profile');button.disabled=true;
  try{
    const res=await api('/api/auth/me',{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({fullName:$('profile-name').value.trim()})});
    if(!res.ok)throw Error('Unable to save profile');
    const profile=await res.json();if(current!==generation)return;
    renderProfile(profile);$('profile-message').textContent='Profile saved.';
  }catch(error){if(current===generation)$('profile-message').textContent=error.message;}
  finally{button.disabled=false;}
});
$('forgot').hidden=true;
readOptions();
$('logout').addEventListener('click',async()=>{
  $('logout').disabled = true;
  try {
    const res=await api('/api/auth/logout',{method:'POST'});
    if (!res.ok && res.status!==401) throw Error('Logout not confirmed by server');
    clearSession('Signed out.');
  } catch { clearSession('Local session cleared. Server logout was not confirmed.'); }
  finally { $('logout').disabled=false; }
});
scan.addEventListener('input',()=>{pendingKey=pendingBody=null;});
scan.addEventListener('submit',async e=>{
  e.preventDefault();
  const button=scan.querySelector('button');
  button.disabled=true;
  const current=generation;
  $('result').hidden=false;
  $('result').textContent='Analyzing...';
  try {
    const body=JSON.stringify({type:$('type').value,content:$('content').value});
    const background=$('background-scan').checked;
    const signature=String(background)+body;
    if(!pendingKey||pendingBody!==signature){pendingKey=crypto.randomUUID();pendingBody=signature;}
    const key=pendingKey;
    const res=await api(background?'/api/jobs':'/api/scans',{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key},body});
    if(!res.ok) throw Error('Scan failed ('+res.status+'). Check input or retry.');
    const data=await res.json();
    if(current!==generation)return;
    if(pendingKey===key){pendingKey=pendingBody=null;}
    if(background){$('result').textContent='Background scan accepted. Job ID: '+data.id;await loadJobs();}
    else{showResult(data);await loadHistory();}
  }catch(error){if(current===generation)$('result').textContent=error.message;}
  finally{button.disabled=false;}
});
function showResult(data){
  $('result').hidden=false;
  if(data.riskReport){
    const report=data.riskReport;
    const lines=['Combined assessment: '+report.level+' · '+report.status,'Policy: '+report.policyVersion,''];
    for(const c of report.components){
      lines.push(c.detector+' · '+c.status+(c.score===null?'':' · '+c.score+'/100 ('+c.scoreKind+')'));
      if(c.level)lines.push('Signals: '+c.level);
      if(c.method)lines.push('Method: '+c.method);
      lines.push('Assessed: '+c.observedAt);
      if(c.errorCode)lines.push('Unavailable: '+c.errorCode);
      for(const item of c.evidence)lines.push('• '+item);
      lines.push('');
    }
    lines.push(...report.guidance,'Scan ID: '+data.id);
    $('result').textContent=lines.join('\n');return;
  }
  $('result').textContent=(data.score===null?'Assessment unavailable':(data.type==='SMS'?'Spam model score: ':data.type==='URL_ML'?'Phishing model score: ':'Risk indicator: ')+data.score+'/100')+' · '+data.level+
    '\n\n'+(data.evidence.length?data.evidence.map(x=>'• '+x).join('\n'):'No configured warning signs found.')+
    '\nMethod: '+data.method+'\nVerify independently before sending money or credentials.\nScan ID: '+data.id;
}
async function loadHistory(){
  if(!tokens)return;
  const current=generation;
  try{
    const res=await api('/api/scans?limit=20');
    if(!res.ok)throw Error('Unable to load scan history');
    const records=await res.json();
    if(current!==generation)return;
    const box=$('history');box.replaceChildren();
    if(!records.length){box.textContent='No scans yet.';return;}
    for(const data of records){
      const row=document.createElement('div');row.className='history-row';
      const label=document.createElement('span');label.textContent=data.type+' · '+data.level+' · '+new Date(data.createdAt).toLocaleString();
      const view=document.createElement('button');view.textContent='View';view.className='secondary';
      view.addEventListener('click',async()=>{try{const response=await api('/api/scans/'+data.id);if(response.ok){const item=await response.json();if(current===generation)showResult(item);}}catch{}});
      const del=document.createElement('button');del.textContent='Delete';del.className='secondary';
      del.addEventListener('click',async()=>{if(!confirm('Delete this scan and its evidence?'))return;
        try{const response=await api('/api/scans/'+data.id,{method:'DELETE'});if(!response.ok)throw Error('Delete failed');
          if(current!==generation)return;
          $('result').hidden=true;$('result').textContent='';await loadHistory();}catch(error){if(current===generation && tokens)alert(error.message);}});
      row.append(label,view,del);box.append(row);
    }
  }catch(error){if(current===generation)$('history').textContent=error.message;}
}
$('reload').addEventListener('click',loadHistory);

async function loadJobs(){
  if(!tokens||jobsFlight)return;
  const current=generation;jobsFlight=true;
  if(jobTimer!==null)clearTimeout(jobTimer);
  jobTimer=null;
  try{
    const res=await api('/api/jobs');
    if(!res.ok)throw Error('Unable to load jobs');
    const jobs=await res.json();
    if(current!==generation)return;
    const box=$('jobs');box.replaceChildren();
    if(!jobs.length)box.textContent='No background jobs yet.';
    let pending=false;
    for(const job of jobs){
      const row=document.createElement('div');row.className='history-row';
      const label=document.createElement('span');
      label.textContent=job.type+' · '+job.state+' · attempts '+job.attempts+(job.errorCode?' · '+job.errorCode:'');
      row.append(label);
      if(job.state==='QUEUED'||job.state==='RUNNING')pending=true;
      if(job.state==='COMPLETED'){
        const view=document.createElement('button');view.textContent='View result';view.className='secondary';
        view.addEventListener('click',async()=>{
          try{
            const response=await api('/api/scans/'+job.id);
            if(!response.ok)throw Error('Result unavailable or deleted.');
            const item=await response.json();if(current===generation)showResult(item);
          }catch(error){if(current===generation)alert(error.message);}
        });row.append(view);
      }
      box.append(row);
    }
    if(pending)jobTimer=setTimeout(loadJobs,2000);
    else if(jobs.some(job=>job.state==='COMPLETED'))await loadHistory();
  }catch(error){if(current===generation)$('jobs').textContent=error.message;}
  finally{if(current===generation)jobsFlight=false;}
}
$('reload-jobs').addEventListener('click',loadJobs);
