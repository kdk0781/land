const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const C=require('../js/market-intel-core'),M=require('../js/map-core'),A=require('../js/apt-core'),I=require('../js/index-recovery');
const enc=x=>Buffer.from(JSON.stringify(x)),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
class E{
 constructor(tag='div',value=''){this.tag=tag;this.value=value;this.children=[];this.textContent='';this.hidden=false;this.disabled=false;this.attrs={};this.style={};this.classList={add(){},remove(){}};this.isConnected=true}
 replaceChildren(...nodes){this.children=nodes;if(this.tag==='select')this.value=nodes[0]?.value||''}
 append(...nodes){this.children.push(...nodes)}setAttribute(k,v){this.attrs[k]=v}
 focus(){}scrollIntoView(){}set src(v){this._src=v;this.onerror?.()}
}
const els={},html=fs.readFileSync('js/map.html','utf8');for(const m of html.matchAll(/<(\w+)[^>]*\bid="([^"]+)"/g))els[m[2]]=new E(m[1]);Object.assign(els['map-period'],{value:'3'});Object.assign(els['map-band'],{value:'all'});Object.assign(els['map-metric'],{value:'tradePrice'});els['map-detail'].hidden=true;
const ys=C.windowMonths(C.shift(C.current(),-1),6),manifest={schema:2,months:ys.map(ym=>({month:ym,source:'molit',hash:String(ym),coverage:{expected:1,fresh:1,rentFresh:1,failed:0,rentFailed:0},integrity:{expected:1,tradeVerified:1,rentVerified:1}}))},mr=enc(manifest),ms=sha(mr),months=manifest.months.map(x=>[x.month,x.source,true,true,x.hash]);
const id='a'.repeat(24),detail=enc({schema:1,units:{[id]:{sales:[[ys.at(-1),1,84.95,90000,8,0,'broker']],rents:[[ys.at(-1),84.95,60000,3]]}}}),filename='detail-'+A.bucket(id)+'-'+sha(detail).slice(0,16)+'.json';
const cat=enc({schema:1,total:1,months,entries:[[id,'서울특별시','중랑구','상봉동','테스트 단지','1',1,3,[84.95]]],buckets:{[A.bucket(id)]:filename},sanitization:{totals:{salesExcluded:0,rentExcluded:0}}}),cs=sha(cat);
const vs=ys.map((ym,i)=>{const a=i<3?[10,100,12,50]:[20,105,15,45];return [ym,'stable',a,[0,null,0,null],a,[0,null,0,null]]});
const market=enc({schema:1,manifestSha:ms,catalogSha:cs,bands:C.bands,months,regions:[['','',vs],...Object.keys(M.places).map(s=>[s,'',vs]),['서울특별시','중랑구',vs]]});
const marker=enc({schema:1,state:'artifact-verified',version:'3.0',files:{'manifest.json':{sha256:ms},'apt-index/catalog.json':{sha256:cs},'apt-index/market.json':{sha256:sha(market),bytes:market.length}}}),release=enc({schema:1,kind:'realdash-index',commit:'b'.repeat(40),manifestSha:ms,catalogSha:cs,marketSha:sha(market),total:1,shardCount:1});
const fallback=process.env.RD_TEST_BACKUP==='1';
const fetcher=async url=>{const k=url.split('?')[0],raw=k.endsWith('/manifest.json')?mr:k.endsWith('/deploy_status.json')?marker:k.endsWith('/release.json')?release:k.endsWith('/catalog.json')&&(!fallback||k.startsWith('https://'))?cat:k.endsWith('/market.json')&&(!fallback||k.startsWith('https://'))?market:k.endsWith(filename)&&(!fallback||k.startsWith('https://'))?detail:null;return {ok:!!raw,status:raw?200:404,arrayBuffer:async()=>raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength)}};
const ctx=vm.createContext({MapIntel:{...M,createMarketLoader:c=>M.createMarketLoader(c,{fetcher,cryptoProvider:crypto.webcrypto})},MarketIntel:C,AptInsight:A,IndexRecovery:{...I,create:options=>I.create({...options,fetcher,cryptoProvider:crypto.webcrypto})},URLSearchParams,console,document:{getElementById:id=>els[id],createElement:t=>new E(t),documentElement:{dataset:{theme:'light'}}},Option:class{constructor(t,v){this.textContent=t;this.value=v}},matchMedia:()=>({matches:false}),localStorage:{setItem(){}},setTimeout,clearTimeout});
const wait=async fn=>{for(let i=0;i<100&&!fn();i++)await new Promise(r=>setTimeout(r,10));assert.ok(fn(),'비동기 UI 확인 실패')};
(async()=>{
 vm.runInContext(fs.readFileSync('js/map-ui.js','utf8'),ctx);await wait(()=>!els['map-refresh'].disabled);
 assert.match(els['map-status'].textContent,fallback?/독립 복구/:/Pages 공개/);assert.equal(els['map-markers'].children.length,51);assert.equal(els['map-region-list'].children.length,17);
 els['map-sido'].value='서울특별시';els['map-sido'].onchange();assert.equal(els['map-region-list'].children.length,1);els['map-region-list'].children[0].onclick();assert.equal(els['map-gu'].value,'중랑구');
 els['map-metric'].value='rentPrice';els['map-metric'].onchange();assert.match(els['map-region-list'].children[0].children[1].textContent,/-10.0%/);
 els['map-period'].value='1';els['map-period'].onchange();els['map-band'].value='mid';els['map-band'].onchange();assert.match(els['map-brief'].href,/mi_area=mid&mi_period=1/);
 await els['map-results'].children[0].onclick();assert.equal(els['map-detail'].hidden,false);assert.equal(els['map-apt-name'].textContent,'테스트 단지');assert.equal(els['map-timeline'].children.length,6);assert.equal(els['map-apt-kpis'].children[0].children[1].textContent,'9.00억');assert.equal(els['map-apt-kpis'].children[1].children[1].textContent,'6.00억');
 assert.match(els['map-apt-link'].href,/area=84.95/);assert.match(decodeURIComponent(els['map-address-link'].href),/테스트 단지/);
 els['map-sido'].value='부산광역시';els['map-sido'].onchange();assert.equal(els['map-detail'].hidden,true);
 els['map-base'].onclick();assert.match(els['map-base-status'].textContent,/실패/);els['map-base'].onclick();assert.equal(els['map-attribution'].hidden,true);els['theme'].onclick();assert.equal(ctx.document.documentElement.dataset.theme,'dark');
 console.log('MAP UI '+(fallback?'backup':'Pages')+' · 17 markers · drilldown · filters · detail KPIs · links · tile failure · theme PASS')
})().catch(e=>{console.error(e);process.exit(1)});
