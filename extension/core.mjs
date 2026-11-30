export const ORIGIN='http://127.0.0.1:8080';
export function captureUrl(value){
 const u=new URL(value);if(!['http:','https:'].includes(u.protocol))throw Error('HTTP(S) only.');return u.origin;
}
export function validate(kind,value,consent){
 if(!consent)throw Error('Confirm consent first.');
 if(!['URL_RISK','SMS_RISK','TEXT'].includes(kind)||typeof value!=='string'||!value.trim()||value.length>20000)throw Error('Enter 1–20,000 characters.');
 if(kind==='URL_RISK'){const u=new URL(value.trim());if(!['http:','https:'].includes(u.protocol)||u.username||u.password)throw Error('HTTP(S) URL without credentials required.');}
 return value.trim();
}
export class Client{
 #access=null;#transport;
 constructor(transport=globalThis.fetch.bind(globalThis)){this.#transport=transport;}
 active(){return !!this.#access;}
 clear(){this.#access=null;}
 async #request(path,body,key){
  const headers={'Accept':'application/json'};if(body!==undefined)headers['Content-Type']='application/json';
  if(this.#access)headers.Authorization='Bearer '+this.#access;if(key)headers['Idempotency-Key']=key;
  const c=new AbortController(),timer=setTimeout(()=>c.abort(),25000);
  try{const r=await this.#transport(ORIGIN+path,{method:path==='/api/auth/me'?'GET':'POST',headers,body:body===undefined?undefined:JSON.stringify(body),credentials:'omit',cache:'no-store',redirect:'error',signal:c.signal});
   if(r.status===401){this.clear();throw Error('Sign in again.');}if(!r.ok)throw Error('Local API HTTP '+r.status);return r.status===204?undefined:await r.json();
  }finally{clearTimeout(timer);}
 }
 async login(email,password){this.clear();if(!email.trim()||!password||password.length>72)throw Error('Enter test credentials.');const t=await this.#request('/api/auth/login',{email:email.trim(),password});if(typeof t?.accessToken!=='string'||!t.accessToken)throw Error('Invalid session.');this.#access=t.accessToken;try{return await this.#request('/api/auth/me');}catch(e){this.clear();throw e;}}
 async scan(kind,value,consent,key){if(!this.active())throw Error('Sign in first.');if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(key))throw Error('Invalid request key.');return this.#request('/api/scans',{type:kind,content:validate(kind,value,consent)},key);}
 async logout(){try{if(this.active())await this.#request('/api/auth/logout');}finally{this.clear();}}
}
export function reportText(r){
 const lines=[String(r.level??'UNKNOWN'),'Method: '+String(r.method??'unknown')];if(typeof r.score==='number')lines.push('Detector score: '+r.score+'/100 (not fraud probability)');
 if(r.riskReport){const x=r.riskReport;lines.push('Policy: '+x.policyVersion,'Status: '+x.status+(x.disagreement?' (detectors disagree)':''));for(const c of x.components??[]){lines.push(c.detector+': '+c.status+' / '+(c.score??'no score')+' / '+(c.scoreKind??'')+' / '+(c.method??''));for(const e of c.evidence??[])lines.push('• '+e);}for(const g of x.guidance??[])lines.push(g);}
 else for(const e of r.evidence??[])lines.push('• '+e);
 return [...lines,'Low signals do not establish safety. Verify independently.','Scan ID: '+String(r.id??'')].join('\n');
}