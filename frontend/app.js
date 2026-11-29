const $ = id => document.getElementById(id);
const auth = $('auth');
const scan = $('scan');
let tokens = null;
let refreshFlight = null;
let generation = 0;
let pendingKey = null;
let pendingBody = null;

function clearSession(message = '') {
  generation++;
  tokens = null;
  refreshFlight = null;
  pendingKey = pendingBody = null;
  $('app-panel').hidden = true;
  $('auth-panel').hidden = false;
  $('profile').textContent = '';
  $('history').replaceChildren();
  $('result').textContent = '';
  $('result').hidden = true;
  $('content').value = '';
  $('password').value = '';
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
async function authenticate(register) {
  if ($('login').disabled || !auth.reportValidity()) return;
  $('login').disabled = $('register').disabled = true;
  $('auth-message').textContent = '';
  const credentials = {email:$('email').value.trim(), password:$('password').value};
  try {
    if (register) {
      const res = await publicPost('/api/auth/register',credentials);
      if (!res.ok) throw Error(res.status===409?'Account cannot be registered. Try signing in.':
        res.status===429?'Too many attempts. Try again later.':'Registration failed. Check email and password requirements.');
    }
    const res = await publicPost('/api/auth/login',credentials);
    if (!res.ok) throw Error(res.status===429?'Too many attempts. Try again later.':'Sign-in failed. Check your credentials.');
    generation++;
    tokens = await res.json();
    const me = await api('/api/auth/me');
    if (!me.ok) throw Error('Unable to load account');
    const profile = await me.json();
    $('profile').textContent = profile.email + ' · ' + profile.role;
    $('auth-panel').hidden = true;
    $('app-panel').hidden = false;
    $('password').value = '';
    await loadHistory();
  } catch (error) { clearSession(error.message); }
  finally { $('login').disabled = $('register').disabled = false; }
}
auth.addEventListener('submit',e=>{e.preventDefault();authenticate(false);});
$('register').addEventListener('click',()=>authenticate(true));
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
    if(!pendingKey||pendingBody!==body){pendingKey=crypto.randomUUID();pendingBody=body;}
    const key=pendingKey;
    const res=await api('/api/scans',{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key},body});
    if(!res.ok) throw Error('Scan failed ('+res.status+'). Check input or retry.');
    const data=await res.json();
    if(current!==generation)return;
    if(pendingKey===key){pendingKey=pendingBody=null;}
    showResult(data);
    await loadHistory();
  }catch(error){if(current===generation)$('result').textContent=error.message;}
  finally{button.disabled=false;}
});
function showResult(data){
  $('result').hidden=false;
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
