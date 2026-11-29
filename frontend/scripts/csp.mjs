import {readFileSync,writeFileSync,readdirSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
const scripts=new Set(),styles=new Set();
function hash(value){return "'sha256-"+createHash('sha256').update(value,'utf8').digest('base64')+"'";}
function walk(dir){
  for(const entry of readdirSync(dir,{withFileTypes:true})){
    const path=join(dir,entry.name);
    if(entry.isDirectory())walk(path);
    else if(entry.name.endsWith('.html')){
      const html=readFileSync(path,'utf8').replace(/\r\n?/g,'\n');
      for(const match of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi)){
        if(!/\bsrc\s*=/i.test(match[1])&&match[2])scripts.add(hash(match[2]));
      }
      for(const match of html.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style\s*>/gi))styles.add(hash(match[1]));
    }
  }
}
walk('out');
const csp="default-src 'self'; script-src 'self' "+[...scripts].join(' ')+"; style-src 'self' "+[...styles].join(' ')+"; connect-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'";
const nginx=readFileSync('nginx.conf','utf8');
if(!nginx.includes('__STATIC_CSP__'))throw new Error('CSP placeholder missing');
writeFileSync('nginx.generated.conf',nginx.replaceAll('__STATIC_CSP__',csp));
console.log('Static CSP generated; inline script hashes:',scripts.size,'style hashes:',styles.size);
