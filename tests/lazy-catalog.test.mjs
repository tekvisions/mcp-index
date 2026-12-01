import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../app.js',import.meta.url),'utf8');
function boot(href){
 const nodes=new Map(),listeners=[],calls=[];
 const element=id=>{if(!nodes.has(id))nodes.set(id,{innerHTML:'<a href="/s/x">x</a>',textContent:'',style:{},dataset:{},children:[],classList:{toggle(){},add(){},remove(){}},setAttribute(){},addEventListener(type,fn){listeners.push([id,type,fn])},querySelectorAll(){return[]}});return nodes.get(id)};
 const document={getElementById:element,querySelector:element,querySelectorAll:()=>[],documentElement:element('html'),body:element('body'),addEventListener(type,fn){listeners.push(['document',type,fn])}};
 const window={scrollY:0,addEventListener(){},matchMedia:()=>({matches:false})};
 const fetch=(url,opts)=>{calls.push([url,opts]);return new Promise(()=>{})};
 vm.runInNewContext(source,{window,document,fetch,localStorage:{getItem:()=>null,setItem(){}},URL,URLSearchParams,location:{href},console});
 return {calls,listeners};
}
test('a plain page view does not download the search snapshot',()=>{
 const {calls}=boot('https://mcp.kymatalabs.com/');
 assert.equal(calls.length,0);
});
test('search or filter intent downloads the snapshot exactly once with revalidation',()=>{
 const {calls,listeners}=boot('https://mcp.kymatalabs.com/');
 const fire=(id,type)=>listeners.filter(l=>l[0]===id&&l[1]===type).forEach(l=>l[2]({target:{}}));
 fire('.controls','focusin');fire('.controls','pointerdown');fire('.colhead','click');
 assert.equal(calls.length,1);
 assert.equal(calls[0][0],'/data.json');
 assert.equal(calls[0][1].cache,'no-cache');
});
test('a deep link with ?q= loads the snapshot immediately',()=>{
 const {calls}=boot('https://mcp.kymatalabs.com/?q=postgres');
 assert.equal(calls.length,1);
});
