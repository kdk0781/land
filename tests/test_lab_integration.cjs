// Run at repository root after applying the patch: node tests/test_lab_integration.cjs
// Exercises actual UI script and repository snapshots in a minimal DOM harness.
// Browser visual rendering is not simulated.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..'),C=require('../js/lab-core.js');
const doc=fs.readFileSync(path.join(root,'js/lab.html'),'utf8');
const ids=[...doc.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);assert.equal(new Set(ids).size,ids.length);
const elems={};class Elem{
 constructor(){this.value='';this.hidden=false;this.disabled=false;this.checked=false;this.innerHTML='';this.textContent='';this.min='';this.max='';this.listeners={};this.classList={toggle(){}}}
 replaceChildren(...a){this.options=a;this.value=a[0]?.value||''}
 append(a){(this.options||=[]).push(a)}
 addEventListener(k,fn){this.listeners[k]=fn}setAttribute(){}showModal(){this.open=true}close(){this.open=false}
 get selectedOptions(){return [{textContent:this.value}]}
}
ids.forEach(i=>elems[i]=new Elem());elems.area.value='all';elems.sort.value='volume';elems.unknown.checked=true;
const storage=new Map();const buttons=[3,6,12].map(n=>Object.assign(new Elem(),{dataset:{period:String(n)}}));
const manifest=JSON.parse(fs.readFileSync(path.join(root,'manifest.json'),'utf8'));
const ctx=vm.createContext({RDLab:C,console,URL,URLSearchParams,TextDecoder,AbortSignal,Intl,Date,Math,Set,Map,JSON,Number,String,Array,Object,Promise,Blob,crypto:require('node:crypto').webcrypto,
 document:{documentElement:{dataset:{theme:'dark'}},getElementById:id=>elems[id]||null,querySelectorAll:()=>buttons},
 localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)},window:{addEventListener(){}},
 location:{href:'http://localhost/js/lab.html',search:''},navigator:{},setTimeout:()=>0,clearTimeout:()=>{},Option:function(t,v){this.textContent=t;this.value=v},
 fetch:async rel=>{const name=rel.replace(/^\.\.\//,'').split('?')[0];const b=fs.readFileSync(path.join(root,name));return {ok:true,json:async()=>JSON.parse(b),arrayBuffer:async()=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)}}});
const code=fs.readFileSync(path.join(root,'js/lab-ui.js'),'utf8');
const run=s=>vm.runInContext(s,ctx);
(async()=>{
 await vm.runInContext(code,ctx);
 assert.equal(elems.results.hidden,false);assert.match(elems.kpis.innerHTML,/매매 거래량\(해제 제외\)/);
 assert.ok(run('activeRows.length')>0);assert.ok(run('unitList.length')>1);
 const loaded=run('rows.length');assert.equal(loaded,manifest.months.slice(-6).reduce((n,m)=>n+m.count,0));
 const id=run('unitList[0].id');run('togglePick('+JSON.stringify(id)+')');assert.equal(run('picks.length'),1);assert.match(elems.compare.innerHTML,/compare-card/);
 run('toggleWatch('+JSON.stringify(id)+')');assert.ok(JSON.parse(storage.get('realdash.watch.v2')).length===1);
 run('detail('+JSON.stringify(id)+')');assert.equal(elems.detail.open,true);assert.match(elems['detail-body'].innerHTML,/계약일/);
 elems.q.value='不存在-abcdef';await run('apply()');assert.equal(run('activeRows.length'),0);assert.match(elems.units.innerHTML,/조건에 맞는 거래가 없습니다/);
 elems.q.value='';await run('apply()');assert.equal(run('rows.length'),loaded);
 assert.equal(run('picks.length'),1);
 console.log('Lab integration passed: '+loaded+' real fixture rows, hash verification, render, compare, detail, watch, search, reset');
})().catch(e=>{console.error(e);process.exit(1)});
