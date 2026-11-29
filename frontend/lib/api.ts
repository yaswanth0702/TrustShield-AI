export type Profile={id:string;email:string;role:string;fullName:string|null;emailVerified:boolean};
type Tokens={accessToken:string;refreshToken:string};
export type Component={detector:string;status:string;score:number|null;scoreKind:string;level:string|null;method:string|null;observedAt:string;errorCode:string|null;evidence:string[]};
export type RiskReport={policyVersion:string;status:string;level:string;disagreement:boolean;components:Component[];guidance:string[]};
export type Scan={id:string;type:string;score:number|null;level:string;evidence:string[];method:string;createdAt:string;riskReport?:RiskReport};
export type Job={id:string;type:string;state:string;attempts:number;priority:number;errorCode:string|null;createdAt:string;deadlineAt:string};
export class HttpError extends Error{
  constructor(public status:number,public code:string){super(code);}
}
const messages:Record<string,string>={MEDIA_SIZE_LIMIT:'Choose a file of at most 8 MiB.',EMPTY_MEDIA:'The file is empty.',UNREADABLE_MEDIA:'The file is unsupported, corrupt, encrypted or exceeds the inspection limits.',MEDIA_QUEUE_LIMIT:'Media job limit reached. Delete old reports or wait for pending jobs.',MEDIA_JOB_NOT_FOUND:'This media job is no longer available.',MEDIA_BUSY:'The media inspector is busy. Try again shortly.',MEDIA_UNAVAILABLE:'Media inspection is temporarily unavailable. Text and URL scans still work.',INVALID_GRAPH_IDENTIFIER:'Enter a bare domain (no URL path) or a non-sensitive template label of at least 8 characters.',GRAPH_LIMIT:'Maximum 100 reviewed scans. Remove older links first.',INVALID_GRAPH_QUERY:'Choose BFS or DFS and one to four hops.',INVALID_SCAN_INPUT:'Check your input and scan type.',IDEMPOTENCY_CONFLICT:'This request conflicts with an earlier submission.',MODEL_UNAVAILABLE:'The trained model is unavailable.',QUOTA_UNAVAILABLE:'Background scanning is temporarily unavailable.',QUEUE_LIMIT:'Too many pending jobs. Try again after they finish.',ASYNC_RATE_LIMIT:'Too many requests. Try again in a minute.',EMAIL_VERIFICATION_REQUIRED:'Verify your email before signing in.',INVALID_OR_EXPIRED_CODE:'Invalid or expired code. Check your details and try again.'};
export function errorText(error:unknown){
  if(error instanceof HttpError)return messages[error.code]??(({400:'Check the submitted details.',401:'Sign in again or check your credentials.',403:'Access denied.',404:'This result is unavailable or was deleted.',409:'This request conflicts with existing data.',429:'Too many attempts. Try again later.',503:'Service temporarily unavailable. Try again.'} as Record<number,string>)[error.status]??('Request failed (HTTP '+error.status+').'));
  return error instanceof TypeError?'Could not reach the service. Check your connection and try again.':error instanceof Error?error.message:'Request failed. Try again.';
}
export async function decode<T>(response:Response):Promise<T>{
  if(!response.ok){
    let code='REQUEST_FAILED';
    try{const body=await response.json();if(typeof body.code==='string')code=body.code;}catch{}
    throw new HttpError(response.status,code);
  }
  if(response.status===204)return undefined as T;
  return await response.json() as T;
}
export function publicPost(path:string,data:unknown){
  return fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),cache:'no-store'});
}
export class Session{
  private tokens:Tokens|null=null;
  private generation=0;
  private refreshing:Promise<boolean>|null=null;
  constructor(private onEnd:(message:string)=>void){}
  current(){return this.generation;}
  active(){return this.tokens!==null;}
  begin(tokens:Tokens){this.generation++;this.tokens=tokens;this.refreshing=null;}
  clear(message:string){this.generation++;this.tokens=null;this.refreshing=null;this.onEnd(message);}
  private refresh(){
    if(!this.tokens)return Promise.resolve(false);
    if(this.refreshing)return this.refreshing;
    const current=this.generation,old=this.tokens.refreshToken;
    this.refreshing=(async()=>{
      try{
        const next=await decode<Tokens>(await publicPost('/api/auth/refresh',{refreshToken:old}));
        if(current!==this.generation)return false;
        this.tokens=next;return true;
      }catch{if(current===this.generation)this.clear('Session expired. Sign in again.');return false;}
      finally{if(current===this.generation)this.refreshing=null;}
    })();
    return this.refreshing;
  }
  async request(path:string,options:RequestInit={},retry=true):Promise<Response>{
    if(!this.tokens)throw new Error('Sign in required');
    const current=this.generation,used=this.tokens.accessToken;
    const headers=new Headers(options.headers);headers.set('Authorization','Bearer '+used);
    const response=await fetch(path,{...options,headers,cache:'no-store'});
    if(current!==this.generation)throw new Error('Session changed');
    if(response.status===401&&retry){
      if(this.tokens?.accessToken!==used||await this.refresh()){
        if(current===this.generation)return this.request(path,options,false);
      }
    }
    if(response.status===401&&current===this.generation)this.clear('Session expired. Sign in again.');
    return response;
  }
  async json<T>(path:string,options:RequestInit={}):Promise<T>{
    const current=this.generation;
    const value=await decode<T>(await this.request(path,options));
    if(current!==this.generation)throw new Error('Session changed');
    return value;
  }
}
export function jsonBody(data:unknown,method='POST'):RequestInit{return {method,headers:{'Content-Type':'application/json'},body:JSON.stringify(data)};}
export function validPassword(value:string){return [...value].length>=12&&new TextEncoder().encode(value).length<=72&&!value.includes('\u0000');}
export const kinds=[['TEXT','Text rules'],['URL','URL rules'],['SMS','SMS model'],['URL_ML','URL model'],['SMS_RISK','SMS combined'],['URL_RISK','URL combined']] as const;
export function kindLabel(type:string){return kinds.find(k=>k[0]===type)?.[1]??type;}
export function human(value:string){return value.replaceAll('_',' ').toLowerCase().replace(/^./,c=>c.toUpperCase());}
export function high(level:string){return ['HIGH','SPAM_SIGNALS','PHISHING_SIGNALS'].includes(level);}
export function tone(level:string){return high(level)||['FAILED','EXPIRED','CANCELLED'].includes(level)?'danger':['REVIEW','PARTIAL','QUEUED','RUNNING','INCONCLUSIVE','UNAVAILABLE'].includes(level)?'warning':'neutral';}
