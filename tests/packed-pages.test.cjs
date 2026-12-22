const assert=require('node:assert/strict');
const fs=require('node:fs');
const http=require('node:http');
const path=require('node:path');
const target=process.argv[2];
function loadHandlers(target){
 const resolved=path.resolve(target);
 if (resolved.endsWith('.js')) return {fallback: require(resolved)};
 const output=resolved.endsWith('functions')?path.dirname(resolved):resolved;
 const functions=path.join(output,'functions');
 const config=JSON.parse(fs.readFileSync(path.join(output,'config.json'),'utf8'));
 const handlers={};
 for (const name of fs.readdirSync(functions)) {
  if (/^details-\d+\.func$/.test(name)) handlers[name]=require(path.join(functions,name,'index.js'));
 }
 return {config, handlers, functions};
}
function handlerFor(store, url){
 if (store.fallback) return store.fallback;
 const parsed=new URL(url,'https://getmcpindex.com');
 let slug=null;
 const match=/^\/s\/([a-z0-9-]+)\/?$/.exec(parsed.pathname);
 if (match) slug=match[1];
 else if (/^\/details(?:-[0-9]+)?$/.test(parsed.pathname) && parsed.searchParams.getAll('route').length===1) slug=parsed.searchParams.get('route');
 const pathForRoute=slug?('/s/'+slug+'/'):parsed.pathname;
 for (const route of store.config.routes) {
  if (!route.src || route.continue || route.has) continue;
  if (new RegExp('^(?:'+route.src+')$').test(pathForRoute) && String(route.dest||'').startsWith('/details-')) {
   const shard=route.dest.match(/details-(\d+)/)[1];
   return store.handlers['details-'+shard+'.func'];
  }
 }
 return store.handlers['details-0.func'];
}
const store=loadHandlers(target);
(async()=>{
 const server=http.createServer((req,res)=>handlerFor(store, req.url)(req,res));
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const base='http://127.0.0.1:'+server.address().port;
 try{
  let r=await fetch(base+'/s/original-current/');assert.equal(r.status,200);let html=await r.text();
  assert.ok(html.includes('org.example/current'));assert.ok(!html.includes('</script><script>alert(1)</script>'));
  assert.ok(!html.includes('"isAccessibleForFree":true'));assert.ok(!html.includes('"publisher":{"@type":"Organization","name":"Kymata Labs"'));
  r=await fetch(base+'/s/original-current');assert.equal(r.status,200);assert.equal(await r.text(),html);
  r=await fetch(base+'/details?route=original-current');assert.equal(r.status,200);assert.equal(await r.text(),html);assert.equal(r.headers.get('x-robots-tag'),null);
  r=await fetch(base+'/s/original-current/',{method:'HEAD'});assert.equal(r.status,200);assert.equal(await r.text(),'');
  r=await fetch(base+'/s/missing/');assert.equal(r.status,200);let t=await r.text();assert.ok(t.includes('noindex,follow'));assert.ok(t.includes('Absence alone does not establish why'));
  r=await fetch(base+'/s/removed/');assert.equal(r.status,200);assert.ok((await r.text()).includes('marks this server as deleted'));
  for(const p of ['/s/not-real/','/details?route=../../.env','/details?route=missing&route=original-current','/s/__proto__/'])assert.equal((await fetch(base+p)).status,404,p);
  assert.equal((await fetch(base+'/s/missing/',{method:'POST'})).status,405);
 }finally{await new Promise(r=>server.close(r));}
 console.log('Packed-page HTTP journeys passed');
})().catch(e=>{console.error(e);process.exitCode=1});
