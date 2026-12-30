const assert=require('node:assert/strict'),crypto=require('node:crypto'),A=require('../js/apt-core'),I=require('../js/index-recovery');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex'),enc=x=>Buffer.from(JSON.stringify(x)),id='a'.repeat(24),bucket=A.bucket(id);
const detail=enc({schema:1,units:{[id]:{sales:[[202612,1,84.95,90000,3,0,'중개']],rents:[[202612,84.95,60000,2]]}}});
const shard='detail-'+bucket+'-'+sha(detail).slice(0,16)+'.json';
const catalog=enc({schema:1,total:1,entries:[[id,'서울','중랑구','상봉동','테스트','1',1,2,[84.95]]],months:[[202612,'molit',true,true,'a'.repeat(16)]],buckets:{[bucket]:shard}});
const manifest=enc({schema:2,months:[{month:202612,source:'molit',hash:'a'.repeat(16)}]});
const commit='b'.repeat(40),raw='https://raw.example/',pin=raw+commit+'/';
const match=enc({schema:1,catalogSha:sha(catalog),manifestSha:sha(manifest)});
const marker=enc({state:'artifact-verified',files:{'apt-index/catalog.json':{sha256:sha(catalog)},'manifest.json':{sha256:sha(manifest)},'apt-index/match.json':{sha256:sha(match)}}});
const pointer=enc({schema:1,kind:'realdash-index',commit,manifestSha:sha(manifest),catalogSha:sha(catalog),matchSha:sha(match),total:1,shardCount:1});
async function run(){
 const files=new Map([['../manifest.json',manifest],['../apt-index/catalog.json',catalog],['../apt-index/'+shard,detail],[raw+'realdash-index/release.json',pointer],[pin+'manifest.json',manifest],[pin+'apt-index/catalog.json',catalog],[pin+'apt-index/'+shard,detail]]);
 files.set('../deploy_status.json',marker);files.set('../apt-index/match.json',match);files.set(pin+'apt-index/match.json',match);
 const requested=[];
 function loader(){return I.create({cryptoProvider:crypto.webcrypto,validateCatalog:A.prepare,rawBase:raw,fetcher:async (url,opts)=>{assert.equal(opts.credentials,'omit');const k=url.split('?')[0];requested.push(k);const b=files.get(k);return {ok:!!b,status:b?200:404,arrayBuffer:async()=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)}}})}
 let l=loader(),c=await l.catalog();assert.equal(l.source(c),'pages');assert.equal((await l.detail(shard,c)).units[id].sales.length,1);assert(!requested.some(p=>p.startsWith(raw)));
 assert.equal((await l.matchIndex(c)).schema,1);files.delete('../apt-index/match.json');assert.equal((await l.matchIndex(c)).catalogSha,sha(catalog));files.set(pin+'apt-index/match.json',enc({schema:1}));await assert.rejects(()=>l.matchIndex(c),/해시 불일치/);files.set(pin+'apt-index/match.json',match);
 files.delete('../apt-index/catalog.json');l=loader();c=await l.catalog();assert.equal(l.source(c),'backup');assert.equal((await l.detail(shard,c)).units[id].rents.length,1);assert(requested.includes(pin+'apt-index/'+shard));
 const invalid=JSON.parse(catalog);invalid.entries[0][8]=[0,10000];files.set('../apt-index/catalog.json',enc(invalid));l=loader();c=await l.catalog();assert.equal(l.source(c),'backup');
 assert.match(I.sanitizationText({sanitization:{totals:{salesExcluded:4,rentExcluded:7}}}),/매매 4건 \/ 전세 7건/);
 files.set('../apt-index/catalog.json',catalog);files.delete('../apt-index/'+shard);l=loader();c=await l.catalog();assert.equal(l.source(c),'pages');assert.equal((await l.detail(shard,c)).units[id].sales.length,1);
 files.set(pin+'apt-index/'+shard,enc({schema:1,units:{}}));await assert.rejects(()=>l.detail(shard,c),/해시 불일치/);
 await assert.rejects(()=>l.detail('../unsafe.json',c),/참조 오류/);
 files.delete('../apt-index/catalog.json');files.set(pin+'apt-index/catalog.json',enc({schema:1,total:0}));await assert.rejects(()=>loader().catalog(),/목록 해시 불일치/);
 files.set(pin+'apt-index/catalog.json',catalog);files.set('../manifest.json',enc({schema:2,months:[{month:202612,source:'molit',hash:'c'.repeat(16)}]}));await assert.rejects(()=>loader().catalog(),/manifest 불일치/);
 files.set('../manifest.json',manifest);files.delete(raw+'realdash-index/release.json');await assert.rejects(()=>loader().catalog(),/HTTP 404/);
 console.log('INDEX RECOVERY: Pages first, catalog 404, shard 404, immutable backup, hash tamper, stale manifest, both unavailable PASS');
}
run().catch(e=>{console.error(e);process.exit(1)});
