const assert=require('node:assert/strict'),crypto=require('node:crypto'),M=require('../js/map-core'),C=require('../js/market-intel-core'),A=require('../js/apt-core');
const enc=x=>Buffer.from(JSON.stringify(x)),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const ys=C.windowMonths(C.shift(C.current(),-1),6),manifest={schema:2,months:ys.map(ym=>({month:ym,source:'molit',hash:String(ym),coverage:{expected:1,fresh:1,rentFresh:1,failed:0,rentFailed:0},integrity:{expected:1,tradeVerified:1,rentVerified:1}}))};
const mr=enc(manifest),ms=sha(mr),cs='a'.repeat(64),commit='b'.repeat(40),months=manifest.months.map(x=>[x.month,x.source,true,true,x.hash]);
const vals=ys.map((ym,i)=>{const a=i<3?[10,100,12,50]:[20,105,8,45];return [ym,'stable',a,[0,null,0,null],a,[0,null,0,null]]});
const market=enc({schema:1,manifestSha:ms,catalogSha:cs,bands:C.bands,months,regions:[['','',vals],['서울특별시','',vals],['서울특별시','중랑구',vals]]});
const marker=enc({schema:1,state:'artifact-verified',version:'3.1',files:{'manifest.json':{sha256:ms},'apt-index/catalog.json':{sha256:cs},'apt-index/market.json':{sha256:sha(market),bytes:market.length}}});
const release=enc({kind:'realdash-index',schema:1,commit,manifestSha:ms,catalogSha:cs,marketSha:sha(market)});
const load=(mode)=>M.createMarketLoader(C,{cryptoProvider:crypto.webcrypto,fetcher:async url=>{const k=url.split('?')[0],raw=k.endsWith('/manifest.json')?mr:k.endsWith('/deploy_status.json')?marker:k.endsWith('/release.json')?release:k.endsWith('/market.json')?k.startsWith('https://')?(mode==='corrupt'?Buffer.from('bad'):market):mode==='pages'?market:null:null;return {ok:!!raw,status:raw?200:404,arrayBuffer:async()=>raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength)}}});
(async()=>{
 assert.equal(Object.keys(M.places).length,17);assert.ok(Object.values(M.places).every(p=>M.position(p).every(v=>v>0&&v<100)));assert.ok(M.tiles().length<=9);
 const p=await load('pages')();assert.equal(p.source,'Pages 공개 경로');assert.equal((await load('backup')()).source,'독립 복구 경로');await assert.rejects(load('corrupt'),/해시 불일치/);
 const cmp=C.compare(p.data,p.data.map.get(C.key('서울특별시','중랑구')),ys.at(-1),3,'mid');assert.ok(Math.abs(M.metric(cmp,'tradePrice').value-5)<1e-8);assert.equal(M.tone(M.metric(cmp,'rentPrice').value,'rentPrice'),'down');assert.equal(M.tone(9,'tradeVolume'),'flat');assert.equal(M.tone(null,'tradePrice'),'pending');
 const missing=C.compare(p.data,p.data.map.get(C.key('','')),ys.at(-1),3,'small');assert.equal(M.metric(missing,'tradePrice').value,null);
 assert.equal(M.chooseArea([59,84.95,114]),84.95);const e={sido:'서울특별시',gu:'중랑구',dong:'상봉동',name:'A&B',address:'1',id:'a'.repeat(24)};assert.match(M.aptLink(e,84.95,ys[0],ys.at(-1)),/area=84.95/);assert.match(M.marketLink(e.sido,e.gu,'mid',3),/mi_area=mid/);assert.ok(decodeURIComponent(M.searchLink(e)).includes('A&B'));
 const r=A.metrics({sales:[[ys.at(-1),1,84.95,90000,4,0,'broker'],[ys.at(-1),2,84.95,900000,4,1,'broker']],rents:[[ys.at(-1),84.95,60000,3]]},84.95,ys[0],ys.at(-1));assert.equal(r.latest,90000);assert.equal(r.rentTotal,3);assert.equal(r.paired.ratio,60000/90000*100);
 console.log('MAP INTELLIGENCE: projection · market Pages/fallback/invalid hash · heat colors · filters · detail/link PASS')
})().catch(e=>{console.error(e);process.exit(1)})
