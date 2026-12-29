const vm=require('node:vm'),fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const C=require('../js/market-intel-core'),enc=x=>Buffer.from(JSON.stringify(x)),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
class Elem{
 constructor(tag='div',val=''){this.tag=tag;this.value=val;this.children=[];this.textContent='';this.hidden=false;this.style={};this.classList={add(){},remove(){}}}
 replaceChildren(...nodes){this.children=nodes;if(this.tag==='select')this.value=nodes[0]?.value||''}
 append(...nodes){this.children.push(...nodes)}
 click(){this.onclick?.()}addEventListener(){}
}
const elems={};const root=new Elem();root.dataset={marketMode:'full'};root.querySelector=s=>elems[s.slice(1)];
Object.defineProperty(root,'innerHTML',{set(html){for(const m of html.matchAll(/<(\w+)[^>]*\bid="([^"]+)"/g)){elems[m[2]]=new Elem(m[1]);}for(const [id,v] of Object.entries({'mi-area':'all','mi-period':'3','mi-history':'12','mi-sort':'volume'}))elems[id].value=v;elems['mi-content'].hidden=true;}});
const end=C.shift(C.current(),-1),ys=C.windowMonths(end,6),manifest={schema:2,months:ys.map(ym=>({month:ym,source:'molit',hash:String(ym),coverage:{expected:1,fresh:1,rentFresh:1,failed:0,rentFailed:0},integrity:{expected:1,tradeVerified:1,rentVerified:1}}))};
const mr=enc(manifest),ms=sha(mr),cs='a'.repeat(64),commit='b'.repeat(40),months=manifest.months.map(x=>[x.month,x.source,true,true,x.hash]);
const vals=ys.map((ym,i)=>{const a=i<3?[10,100,12,50]:[20,105,15,55];return [ym,'stable',a,[0,null,0,null],a,[0,null,0,null]]});
const market=enc({schema:1,manifestSha:ms,catalogSha:cs,bands:C.bands,months,regions:[['','',vals],['서울','',vals],['서울','중랑구',vals]]});
const marker=enc({state:'artifact-verified',version:'3.0',files:{'manifest.json':{sha256:ms},'apt-index/catalog.json':{sha256:cs},'apt-index/market.json':{sha256:sha(market),bytes:market.length}}});
const release=enc({kind:'realdash-index',schema:1,commit,manifestSha:ms,catalogSha:cs,marketSha:sha(market)});
const fallback=process.env.RD_TEST_BACKUP==='1';let copied='',prints=0,downloads=0;
const ctx=vm.createContext({MarketIntel:C,Node:Elem,console,TextDecoder,URLSearchParams,AbortSignal,crypto:crypto.webcrypto,Option:class{constructor(t,v){this.textContent=t;this.value=v}},location:{search:''},document:{getElementById:id=>id==='market-intelligence'?root:null,createElement:t=>{const e=new Elem(t);if(t==='a')e.click=()=>downloads++;return e},body:new Elem(),documentElement:{dataset:{}}},window:{print(){prints++}},navigator:{clipboard:{writeText:async t=>{copied=t}}},Blob,URL:{createObjectURL:()=> 'blob:test',revokeObjectURL(){}},setTimeout:fn=>{fn();return 1},fetch:async url=>{const k=url.split('?')[0],b=k.endsWith('/manifest.json')?mr:k.endsWith('/deploy_status.json')?marker:k.endsWith('/release.json')?release:k.endsWith('/market.json')&&(!fallback||k.startsWith('https://'))?market:null;return {ok:!!b,status:b?200:404,arrayBuffer:async()=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)}}});
const text=e=>[e.textContent,...e.children.map(text)].join(' ');
(async()=>{
 vm.runInContext(fs.readFileSync('js/market-intel-ui.js','utf8'),ctx);
 for(let i=0;i<100&&elems['mi-content'].hidden;i++)await new Promise(r=>setTimeout(r,20));
 assert.equal(elems['mi-content'].hidden,false,elems['mi-live'].textContent);
 assert.match(elems['mi-live'].textContent,fallback?/독립 복구/:/Pages 공개/);
 assert.match(text(elems['mi-cards']),/상승/);assert.match(text(elems['mi-cards']),/\+5.0%/);
 assert.equal(elems['mi-ranking'].children.length,1);assert.equal(elems['mi-timeline'].children.length,6);
 elems['mi-sido'].value='서울';elems['mi-sido'].onchange();assert.match(text(elems['mi-ranking']),/중랑구/);
 elems['mi-gu'].value='중랑구';elems['mi-gu'].onchange();assert.match(elems['mi-report'].textContent,/중랑구/);
 elems['mi-office'].value='테스트 중개사';elems['mi-office'].oninput();await elems['mi-copy'].onclick();assert.match(copied,/테스트 중개사/);elems['mi-print'].onclick();assert.equal(prints,1);elems['mi-csv'].onclick();assert.equal(downloads,1);
 elems['mi-area'].value='small';elems['mi-area'].onchange();assert.match(text(elems['mi-cards']),/대기/);
 console.log('MARKET UI: '+(fallback?'fallback':'Pages')+' · region, area, rank, briefing, copy, print and CSV PASS');
})().catch(e=>{console.error(e);process.exit(1)});
