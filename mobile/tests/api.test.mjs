import test from 'node:test';
import assert from 'node:assert/strict';
import {Client,localOrigin,validPassword,validateMedia,validateScan,MEDIA_MAX,ApiError} from '../src/api.ts';
const id='550e8400-e29b-41d4-a716-446655440000';
const profile={id,email:'test@example.invalid',role:'USER',fullName:'Test',emailVerified:false};
const response=(body,status=200)=>new Response(body===undefined?null:JSON.stringify(body),{status});
const login=()=>response({accessToken:'old',refreshToken:'refresh'});
test('local development only; no arbitrary hosts',()=>{
  assert.equal(localOrigin('ios',true),'http://127.0.0.1:8080');
  assert.equal(localOrigin('android',true),'http://10.0.2.2:8080');
  assert.throws(()=>localOrigin('ios',false));assert.throws(()=>new Client('https://example.com'));
});
test('validation of passwords, input and media boundaries',()=>{
  assert.ok(validPassword('a'.repeat(12)));assert.ok(!validPassword('short'));
  assert.ok(!validPassword('😀'.repeat(19)));assert.ok(!validPassword('long enough\0password'));
  assert.throws(()=>validateScan('URL','javascript:alert(1)'));assert.throws(()=>validateScan('TEXT',' '));
  validateScan('URL_RISK','https://example.invalid');validateMedia('a.PDF',MEDIA_MAX);
  assert.throws(()=>validateMedia('a.mp4',MEDIA_MAX+1));assert.throws(()=>validateMedia('a.exe',12));assert.throws(()=>validateMedia('a.pdf',0));
});
test('register requires consent and confirmation; no request if invalid',async()=>{
  let calls=0;const c=new Client(localOrigin('ios',true),async()=>{calls++;return response({status:'registered'},201);});
  await assert.rejects(c.register('x@example.invalid','test-password','Test','different',true));
  await assert.rejects(c.register('x@example.invalid','test-password','Test','test-password',false));
  assert.equal(calls,0);await c.register('x@example.invalid','test-password','Test','test-password',true);assert.equal(calls,1);
});
test('login, concurrent refresh rotation and same idempotency key on retry',async()=>{
  let refreshes=0;const submissions=[];
  const c=new Client(localOrigin('ios',true),async(url,o)=>{
    const path=new URL(url).pathname;
    if(path.endsWith('/login'))return login();
    if(path.endsWith('/me'))return response(profile);
    if(path.endsWith('/refresh')){refreshes++;await new Promise(r=>setTimeout(r,15));return response({accessToken:'new',refreshToken:'new-refresh'});}
    if(path.endsWith('/scans')){submissions.push(o.headers.get('Idempotency-Key'));return o.headers.get('Authorization')==='Bearer old'?response({},401):response({id},201);}
    if(path.endsWith('/jobs'))return o.headers.get('Authorization')==='Bearer old'?response({},401):response([]);
    throw Error('unexpected');
  });
  await c.login('test@example.invalid','test-password');
  await Promise.all([c.submitScan('TEXT','example',false,id),c.jobs()]);
  assert.equal(refreshes,1);assert.deepEqual(submissions,[id,id]);
});
test('media binary contract and logout revocation failure clears session',async()=>{
  const c=new Client(localOrigin('android',true),async(url,o)=>{
    if(url.endsWith('/login'))return login();if(url.endsWith('/me'))return response(profile);
    if(url.endsWith('/media/jobs')){assert.equal(o.headers.get('Content-Type'),'application/octet-stream');assert.equal(o.headers.get('Idempotency-Key'),id);assert.equal(o.body.byteLength,3);return response({id,state:'QUEUED'},202);}
    if(url.endsWith('/logout'))return response({},503);throw Error('unexpected');
  });
  await c.login(profile.email,'test-password');assert.equal((await c.submitMedia(new Uint8Array([1,2,3]).buffer,id)).state,'QUEUED');
  await assert.rejects(c.logout(),ApiError);assert.equal(c.active(),false);await assert.rejects(c.scans());
});
test('no network retry after ambiguous submission failure',async()=>{
  let n=0;const c=new Client(localOrigin('ios',true),async(url)=>{
    if(url.endsWith('/login'))return login();if(url.endsWith('/me'))return response(profile);n++;throw Error('offline');
  });
  await c.login(profile.email,'test-password');await assert.rejects(c.submitScan('TEXT','example',true,id));assert.equal(n,1);
});

test('failed refresh clears credentials and does not replay request',async()=>{
  let calls=0;const c=new Client(localOrigin('ios',true),async(url)=>{
    if(url.endsWith('/login'))return login();if(url.endsWith('/me'))return response(profile);
    if(url.endsWith('/refresh'))return response({},401);calls++;return response({},401);
  });
  await c.login(profile.email,'test-password');await assert.rejects(c.jobs());assert.equal(calls,1);assert.equal(c.active(),false);
});
test('owner IDs are validated before constructing paths',async()=>{
  const c=new Client(localOrigin('ios',true),async()=>{throw Error('unexpected transport');});
  assert.throws(()=>c.scan('../auth/me'));assert.throws(()=>c.deleteMedia('bad'));
});
test('session generation prevents late response after clearing',async()=>{
  let release;const c=new Client(localOrigin('ios',true),async(url)=>{
    if(url.endsWith('/login'))return login();if(url.endsWith('/me'))return response(profile);
    return new Promise(resolve=>{release=()=>resolve(response([]));});
  });
  await c.login(profile.email,'test-password');const pending=c.jobs();c.clear();release();
  await assert.rejects(pending,/Session changed/);
});
