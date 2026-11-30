// Local preview only. No configurable remote server or persisted credentials.
export type Profile={id:string;email:string;role:string;fullName:string|null;emailVerified:boolean};
export type Tokens={accessToken:string;refreshToken:string};
export type Component={detector:string;status:string;score:number|null;scoreKind:string;level:string|null;method:string|null;evidence:string[]};
export type Risk={policyVersion:string;status:string;level:string;disagreement:boolean;components:Component[];guidance:string[]};
export type Scan={id:string;type:string;score:number|null;level:string;evidence:string[];method:string;createdAt:string;riskReport?:Risk};
export type Job={id:string;type:string;state:string;attempts:number;errorCode:string|null;createdAt:string;deadlineAt:string};
export type MediaReport={format:string;method:string;authenticity:string;status:string;textCharacters:number;qrDetected:boolean;qrDecoded:boolean;evidence:string[];limitations:string[];authenticityAssessments:{task:string;status:string;score:number|null;modelVersion:string|null}[]};
export type MediaJob={id:string;state:string;attempts:number;errorCode:string|null;createdAt:string;deadline:string;retentionUntil:string;report:MediaReport|null};
export const KINDS=[['TEXT','Text rules'],['URL','URL rules'],['SMS','SMS model'],['URL_ML','URL model'],['SMS_RISK','SMS combined'],['URL_RISK','URL combined']] as const;
export type Kind=typeof KINDS[number][0];
export const MEDIA_MAX=8*1024*1024;
export function localOrigin(platform:string,dev:boolean){
  if(!dev||!['ios','android'].includes(platform))throw new Error('Local simulator development only.');
  return platform==='android'?'http://10.0.2.2:8080':'http://127.0.0.1:8080';
}
export function validPassword(s:string){
  // UTF-8 byte count without requiring a native TextEncoder polyfill.
  let bytes=0;
  for(const ch of s){const n=ch.codePointAt(0)!;bytes+=n<=0x7f?1:n<=0x7ff?2:n<=0xffff?3:4;}
  return [...s].length>=12&&s.length<=72&&bytes<=72&&!s.includes('\0');
}
export function validateScan(kind:Kind,content:string){
  if(!KINDS.some(([k])=>k===kind)||!content.trim()||content.length>20000)throw new Error('Enter 1–20,000 characters and choose a scan type.');
  if(['URL','URL_ML','URL_RISK'].includes(kind)){
    // Server validates the full URL. Never open it here.
    if(!/^https?:\/\/\S+$/i.test(content.trim()))throw new Error('Enter a complete HTTP or HTTPS URL.');
  }
}
export function validateMedia(name:string,size:number){
  if(!/\.(pdf|png|jpe?g|wav|mp3|mp4)$/i.test(name))throw new Error('Choose PDF, PNG, JPEG, WAV, MP3 or MP4.');
  if(!Number.isSafeInteger(size)||size<1||size>MEDIA_MAX)throw new Error('Choose a non-empty file no larger than 8 MiB.');
}
export class ApiError extends Error{
  status:number;
  constructor(status:number){super(({400:'Check your input or file format.',401:'Sign in again or check your credentials.',403:'Access denied. Email verification may be required.',404:'This item is unavailable.',409:'Duplicate account or conflicting request.',413:'File exceeds the size limit.',429:'Request limit reached. Try later.',503:'Service temporarily unavailable.'} as Record<number,string>)[status]??('Request failed (HTTP '+status+').'));this.status=status;}
}
export function message(e:unknown){return e instanceof Error?e.message:'Request failed.';}
type Fetcher=typeof fetch;
type Options=RequestInit;
function json(data:unknown,method='POST'):Options{return {method,headers:{'Content-Type':'application/json'},body:JSON.stringify(data)};}
function idPath(id:string){if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id))throw new Error('Invalid result ID.');return id;}
function validateTokens(t:Tokens){if(typeof t?.accessToken!=='string'||!t.accessToken||typeof t.refreshToken!=='string'||!t.refreshToken)throw new Error('Invalid session response.');return t;}
export class Client{
  private tokens:Tokens|null=null;
  private generation=0;
  private refreshing:Promise<void>|null=null;
  private readonly origin:string;
  private readonly transport:Fetcher;
  constructor(origin:string,transport:Fetcher=fetch){
    if(!['http://127.0.0.1:8080','http://10.0.2.2:8080'].includes(origin))throw new Error('Only the local simulator API is allowed.');
    this.origin=origin;this.transport=transport;
  }
  active(){return this.tokens!==null;}
  clear(){this.generation++;this.tokens=null;this.refreshing=null;}
  private async raw<T>(path:string,options:Options={},access?:string,timeout=30000):Promise<T>{
    if(!/^\/api\/[a-zA-Z0-9/?=&._-]+$/.test(path)||path.includes('..'))throw new Error('Invalid API path.');
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
    const headers=new Headers(options.headers);
    headers.set('Accept','application/json');if(access)headers.set('Authorization','Bearer '+access);
    try{
      const response=await this.transport(this.origin+path,{...options,headers,signal:controller.signal,redirect:'error',cache:'no-store'});
      if(!response.ok)throw new ApiError(response.status);
      if(response.status===204)return undefined as T;
      try{return await response.json() as T;}catch{throw new Error('Invalid service response.');}
    }catch(e){
      if(e instanceof ApiError)throw e;
      if(controller.signal.aborted)throw new Error('Request timed out. Refresh history or retry the same submission.');
      if(e instanceof Error&&e.message==='Invalid service response.')throw e;
      throw new Error('Could not reach the local service. Check Docker and the simulator connection.');
    }finally{clearTimeout(timer);}
  }
  async register(email:string,password:string,fullName:string,confirmPassword:string,acceptTerms:boolean){
    if(!fullName.trim()||fullName.trim().length>100||!email.trim()||!validPassword(password)||password!==confirmPassword||!acceptTerms)throw new Error('Check name, email, matching password and local preview consent.');
    await this.raw('/api/auth/register',json({email:email.trim(),password,fullName:fullName.trim(),confirmPassword,acceptTerms}));
  }
  async login(email:string,password:string){
    if(!email.trim()||!validPassword(password))throw new Error('Enter your email and valid test password.');
    this.clear();const g=this.generation;
    const t=validateTokens(await this.raw<Tokens>('/api/auth/login',json({email:email.trim(),password})));
    if(g!==this.generation)throw new Error('Session changed.');
    this.tokens=t;
    try{return await this.profile();}catch(e){if(g===this.generation)this.clear();throw e;}
  }
  private refresh(g:number){
    if(this.refreshing)return this.refreshing;
    if(!this.tokens)throw new Error('Sign in required.');
    const old=this.tokens.refreshToken;
    this.refreshing=(async()=>{
      try{
        const next=validateTokens(await this.raw<Tokens>('/api/auth/refresh',json({refreshToken:old})));
        if(g!==this.generation)throw new Error('Session changed.');
        this.tokens=next;
      }catch(e){if(g===this.generation)this.clear();throw e;}
      finally{if(g===this.generation)this.refreshing=null;}
    })();
    return this.refreshing;
  }
  async request<T>(path:string,options:Options={},timeout=30000):Promise<T>{
    if(!this.tokens)throw new Error('Sign in required.');
    const g=this.generation,used=this.tokens.accessToken;
    try{
      let result:T;
      try{result=await this.raw<T>(path,options,used,timeout);}
      catch(e){
        if(!(e instanceof ApiError)||e.status!==401||g!==this.generation)throw e;
        if(this.tokens?.accessToken===used)await this.refresh(g);
        if(g!==this.generation||!this.tokens)throw new Error('Session changed.');
        result=await this.raw<T>(path,options,this.tokens.accessToken,timeout);
      }
      if(g!==this.generation)throw new Error('Session changed.');
      return result;
    }catch(e){if(g===this.generation&&e instanceof ApiError&&e.status===401)this.clear();throw e;}
  }
  profile(){return this.request<Profile>('/api/auth/me');}
  updateName(fullName:string){
    if(!fullName.trim()||fullName.trim().length>100)throw new Error('Enter a name of at most 100 characters.');
    return this.request<Profile>('/api/auth/me',json({fullName:fullName.trim()},'PATCH'));
  }
  async logout(){try{await this.request<void>('/api/auth/logout',{method:'POST'});}finally{this.clear();}}
  scans(){return this.request<Scan[]>('/api/scans?limit=20');}
  scan(id:string){return this.request<Scan>('/api/scans/'+idPath(id));}
  deleteScan(id:string){return this.request<void>('/api/scans/'+idPath(id),{method:'DELETE'});}
  jobs(){return this.request<Job[]>('/api/jobs');}
  submitScan(kind:Kind,content:string,background:boolean,key:string){
    validateScan(kind,content);const opts=json({type:kind,content:content.trim()});
    opts.headers={'Content-Type':'application/json','Idempotency-Key':idPath(key)};
    return background?this.request<Job>('/api/jobs',opts):this.request<Scan>('/api/scans',opts);
  }
  mediaJobs(){return this.request<MediaJob[]>('/api/media/jobs');}
  mediaJob(id:string){return this.request<MediaJob>('/api/media/jobs/'+idPath(id));}
  deleteMedia(id:string){return this.request<void>('/api/media/jobs/'+idPath(id),{method:'DELETE'});}
  submitMedia(bytes:ArrayBuffer,key:string){
    if(!bytes.byteLength||bytes.byteLength>MEDIA_MAX)throw new Error('Invalid file size.');
    return this.request<MediaJob>('/api/media/jobs',{method:'POST',headers:{'Content-Type':'application/octet-stream','Idempotency-Key':idPath(key)},body:bytes},60000);
  }
}
