import {Client,ORIGIN,captureUrl,reportText} from './core.mjs';
const $=id=>document.getElementById(id),api=new Client();let busy=false,key=null;
function status(s){$('status').textContent=s;}
function reset(){key=null;$('content').value='';$('consent').checked=false;$('result').textContent='';$('result').hidden=true;}
function signedOut(){reset();$('user').textContent='';$('email').value='';$('password').value='';$('workspace').hidden=true;$('loginPanel').hidden=false;}
async function run(fn){if(busy)return;busy=true;status('');const fields=[...document.querySelectorAll('button,input,select,textarea')];fields.forEach(x=>x.disabled=true);try{await fn();}catch(e){status(e instanceof Error?e.message:'Request failed. Check Docker.');if(!api.active())signedOut();}finally{fields.forEach(x=>x.disabled=false);busy=false;}}
$('login').onclick=()=>run(async()=>{const p=$('password').value;$('password').value='';const user=await api.login($('email').value,p);$('email').value='';$('user').textContent=String(user.email??'Signed in');$('loginPanel').hidden=true;$('workspace').hidden=false;});
$('capture').onclick=()=>run(async()=>{const [tab]=await chrome.tabs.query({active:true,currentWindow:true});if(!tab?.url)throw Error('No accessible current tab.');reset();$('kind').value='URL_RISK';$('content').value=captureUrl(tab.url);status('Origin captured. Not submitted.');});
for(const id of ['kind','content'])$(id).addEventListener('input',()=>{key=null;$('consent').checked=false;$('result').hidden=true;$('result').textContent='';});
$('scan').onclick=()=>run(async()=>{key??=crypto.randomUUID();const r=await api.scan($('kind').value,$('content').value,$('consent').checked,key);reset();$('result').textContent=reportText(r);$('result').hidden=false;status('Assessment saved.');});
$('logout').onclick=()=>run(async()=>{try{await api.logout();status('Signed out.');}catch{status('Signed out locally; server revocation unconfirmed.');}finally{signedOut();}});
$('web').onclick=()=>chrome.tabs.create({url:ORIGIN});
window.addEventListener('pagehide',()=>{api.clear();reset();$('password').value='';});
