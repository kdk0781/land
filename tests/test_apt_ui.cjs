// DOM harness tests actual UI event handlers, fixture catalog and hashed detail payloads.
const fs=require('node:fs'),crypto=require('node:crypto'),vm=require('node:vm'),assert=require('node:assert/strict'),A=require('../js/apt-core');
const doc=fs.readFileSync('js/apt.html','utf8'),ids=[...doc.matchAll(/\bid="([^"]+)"/g)].map(x=>x[1]);assert.equal(new Set(ids).size,ids.length);
class Elem{
 constructor(tag='div'){this.tag=tag;this.value='';this.children=[];this.hidden=false;this.textContent='';this.classList={toggle(){}};this.checked=false;this.listeners={};this.clientWidth=0;this.clientHeight=0}
 replaceChildren(...nodes){this.children=nodes;if(this.tag==='select')this.value=nodes[0]?.value??''}
 append(...nodes){this.children.push(...nodes)}
 get options(){return this.children}
 addEventListener(name,fn){this.listeners[name]=fn}setAttribute(){}scrollIntoView(){}
}
const elems=Object.fromEntries(ids.map(id=>[id,new Elem()]));for(const k of ['sido','gu','area','from','to'])elems[k].tag='select';for(const k of ['detail','more-results','more-history'])elems[k].hidden=true;
const first='a'.repeat(24),second='b'.repeat(24),data={sales:[[202611,1,84.95,90000,4,0,'중개거래'],[202612,1,84.95,100000,7,1,'중개거래']],rents:[[202611,84.95,60000,3]]};
const catalog={schema:1,total:2,months:[[202611,'molit',true,true,'x'],[202612,'molit',true,true,'y']],entries:[[first,'서울','중랑구','상봉동','단지A','1',2,3,[84.95]],[second,'서울','중랑구','상봉동','단지B','2',2,3,[84.95]]],buckets:{}},files={};
for(const id of [first,second]){const b=A.bucket(id),blob=Buffer.from(JSON.stringify({schema:1,units:{[id]:data}})),hash=crypto.createHash('sha256').update(blob).digest('hex').slice(0,16),p='detail-'+b+'-'+hash+'.json';catalog.buckets[b]=p;files[p]=blob}
files['catalog.json']=Buffer.from(JSON.stringify(catalog));
files['manifest.json']=Buffer.from(JSON.stringify({schema:2,months:catalog.months.map(m=>({month:m[0],source:m[1],hash:m[4]}))}));
const fallback=process.env.RD_TEST_BACKUP==='1';
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
files['release.json']=Buffer.from(JSON.stringify({schema:1,kind:'realdash-index',commit:'a'.repeat(40),manifestSha:sha(files['manifest.json']),catalogSha:sha(files['catalog.json']),total:catalog.total,shardCount:Object.keys(catalog.buckets).length}));
let saved=null;const requests=[],location={href:'https://example.test/js/apt.html',search:''};
const ctx=vm.createContext({AptInsight:A,console,URL,URLSearchParams,TextDecoder,AbortSignal,crypto:crypto.webcrypto,document:{documentElement:{dataset:{theme:'light'}},getElementById:k=>elems[k],createElement:t=>new Elem(t)},Option:function(t,v){this.textContent=t;this.value=String(v)},MutationObserver:class{observe(){}},ResizeObserver:class{observe(){}},window:{addEventListener(){}},localStorage:{getItem:()=>saved,setItem:(k,v)=>{saved=v}},navigator:{},location,matchMedia:()=>({matches:false}),setTimeout:fn=>{fn();return 1},clearTimeout(){},fetch:async path=>{const key=path.split('?')[0].split('/').at(-1);requests.push(key);const b=fallback&&path.startsWith('../apt-index/')?undefined:files[key];return {ok:!!b,arrayBuffer:async()=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)}}});
const wait=async()=>{for(let i=0;i<100;i++){if(elems.results.children.length===2)return;await new Promise(r=>setTimeout(r,20))}throw Error('catalog load timeout')},text=e=>[e.textContent,...(e.children||[]).map(text)].join(' ');
(async()=>{
 vm.runInContext(fs.readFileSync('js/my-core.js','utf8'),ctx);
 vm.runInContext(fs.readFileSync('js/index-recovery.js','utf8'),ctx);
 vm.runInContext(fs.readFileSync('js/apt-ui.js','utf8'),ctx);
 await wait();assert.deepEqual(requests,fallback?['manifest.json','deploy_status.json','catalog.json','release.json','manifest.json','catalog.json']:['manifest.json','deploy_status.json','catalog.json']);if(fallback)assert.match(elems['index-status'].textContent,/복구 경로/);assert.equal(elems.results.children.length,2);
 await elems.results.children[0].children[0].onclick();assert.equal(elems.detail.hidden,false);assert.equal(elems.kpis.children.length,9);assert.match(text(elems.kpis),/9.00억/);assert.match(text(elems.kpis),/6.00억/);
 elems['my-save'].onclick();assert.match(elems['my-save'].textContent,/관심 해제/);assert.match(elems['my-open'].href,/my.html/);assert.equal(JSON.parse(saved).favorites.length,1);assert.equal(JSON.parse(saved).recent.length,1);
 await elems['add-primary'].onclick();assert.match(text(elems.compare),/단지A/);await elems.results.children[1].children[1].onclick();assert.match(text(elems.compare),/단지B/);assert.equal(requests.filter(x=>x.startsWith('detail-')).length,2);
 elems.query.value='없는단지';elems.query.listeners.input();assert.match(text(elems.results),/검색 결과가 없습니다/);
 await elems.refresh.onclick();assert.match(text(elems.compare),/단지A/);assert.match(text(elems.compare),/단지B/);
 elems['clear-compare'].onclick();assert.match(text(elems.compare),/비교 담기/);console.log('APT UI: lazy fetch, hash check, detail and KPI render, comparison, empty search, refresh, clear PASS');
})().catch(e=>{console.error(e);process.exit(1)});
