/* v3.5.1 verified regional assets and content-hash cache. Public data only. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.RegionIndex=api})(globalThis,function(){
'use strict';
const SHA=/^[a-f0-9]{64}$/,COMMIT=/^[a-f0-9]{40}$/,REG=/^apt-index\/match-region-[a-f0-9]{16}\.json$/,DIR='apt-index/match-regions.json',BOUND='smart-map/boundaries.json',MAX=32*1024*1024,RAW='https://raw.githubusercontent.com/kdk0781/land/';
const assert=(ok,msg)=>{if(!ok)throw Error(msg)},parse=b=>JSON.parse(new TextDecoder().decode(b));
function create({fetcher=(...args)=>fetch(...args),cryptoProvider=globalThis.crypto,cacheProvider=globalThis.caches,rawBase=RAW}={}){
 const stamp=()=>Date.now(),promises=new Map();
 const hash=async b=>[...new Uint8Array(await cryptoProvider.subtle.digest('SHA-256',b))].map(v=>v.toString(16).padStart(2,'0')).join('');
 async function fetchBytes(url,immutable=false){const r=await fetcher(url,{cache:immutable?'default':'no-store',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(30000)});assert(r.ok,'HTTP '+r.status+' · '+url.split('?')[0].split('/').at(-1));const n=Number(r.headers?.get('content-length')||0);assert(n<=MAX,'파일 크기 초과');const b=new Uint8Array(await r.arrayBuffer());assert(b.length&&b.length<=MAX,'파일 크기 오류');return b}
 async function cached(url,sha,expectedSize=null){assert(SHA.test(sha||''),'공개 해시 없음');const key='https://kdk0781.github.io/land/.rd-public-cache/'+sha;let store=null;
  try{store=await cacheProvider?.open('realdash-public-v351');const hit=await store?.match(key);if(hit){const b=new Uint8Array(await hit.arrayBuffer());if(b.length<=MAX&&(!expectedSize||b.length===expectedSize)&&await hash(b)===sha)return b;await store.delete(key)}}catch{}
  const b=await fetchBytes(url,true);assert((!expectedSize||b.length===expectedSize)&&await hash(b)===sha,'공개 파일 해시/크기 불일치');
  try{if(store){await store.put(key,new Response(b));const keys=await store.keys();for(const old of keys.slice(0,Math.max(0,keys.length-28)))await store.delete(old)}}catch{}return b;
 }
 async function backup(ctx){if(ctx.backup)return ctx.backup;const task=(async()=>{let r=parse(await fetchBytes(rawBase+'realdash-index/release.json?rd='+stamp()));
  assert(r?.schema===1&&r.kind==='realdash-index'&&COMMIT.test(r.commit)&&r.manifestSha===ctx.manifestSha&&SHA.test(r.catalogSha),'백업 버전 불일치');return r})();ctx.backup=task;task.catch(()=>{if(ctx.backup===task)ctx.backup=null});return task}
 async function open(){const [raw,markerRaw]=await Promise.all([fetchBytes('../manifest.json?rd='+stamp()),fetchBytes('../deploy_status.json?rd='+stamp()).catch(()=>null)]),m=parse(raw);assert(m.schema===2&&m.months?.length,'manifest 형식 오류');const manifestSha=await hash(raw);let marker=null;try{const d=markerRaw?parse(markerRaw):null;if(d?.state==='artifact-verified'&&d.files?.['manifest.json']?.sha256===manifestSha)marker=d}catch{};promises.clear();return {manifest:m,manifestSha,marker,backup:null}}
 async function asset(ctx,path,shaHint=null,size=null){assert(path===DIR||path===BOUND||REG.test(path),'허용되지 않은 파일');const key=ctx.manifestSha+':'+path+':'+(shaHint||'');if(promises.has(key))return promises.get(key);
  const task=(async()=>{let error;const rec=ctx.marker?.files?.[path];if(rec&&(!shaHint||rec.sha256===shaHint)){try{return {data:parse(await cached('../'+path+'?sha='+rec.sha256,rec.sha256,size||rec.bytes)),source:'pages',sha:rec.sha256}}catch(e){error=e}}
   try{const b=await backup(ctx),sha=b.assets?.[path];assert(!shaHint||sha===shaHint,'백업 파일 버전 불일치');return {data:parse(await cached(rawBase+b.commit+'/'+path,sha,size)),source:'backup',sha}}catch(e){throw Error((error?error.message+' / ':'')+e.message)}
  })();promises.set(key,task);task.catch(()=>{if(promises.get(key)===task)promises.delete(key)});return task;
 }
 function sameMonths(a,m){return JSON.stringify(a.map(x=>[x[0],x[1],x[4]]))===JSON.stringify([...m.months].sort((a,b)=>a.month-b.month).map(x=>[x.month,x.source,x.hash]))}
 async function directory(ctx){const r=await asset(ctx,DIR),d=r.data;assert(d.schema===1&&d.manifestSha===ctx.manifestSha&&SHA.test(d.catalogSha)&&Array.isArray(d.regions)&&d.regions.length&&sameMonths(d.months,ctx.manifest),'지역 목록 버전/형식 오류');const names=new Set(),paths=new Set();let total=0;
  for(const x of d.regions){assert(typeof x.sido==='string'&&x.sido&&!names.has(x.sido)&&REG.test(x.path)&&!paths.has(x.path)&&SHA.test(x.sha256)&&x.path.includes(x.sha256.slice(0,16))&&Number.isInteger(x.total)&&x.total>0&&Array.isArray(x.districts)&&x.districts.every(v=>typeof v==='string')&&Number.isInteger(x.bytes)&&x.bytes>0&&x.bytes<=MAX,'지역 목록 오류');names.add(x.sido);paths.add(x.path);total+=x.total}assert(total===d.total,'지역 합계 오류');
  const expected=r.source==='pages'?ctx.marker.files['apt-index/catalog.json'].sha256:(await backup(ctx)).catalogSha;assert(d.catalogSha===expected,'지역 목록 단지 인덱스 버전 오류');return {d,source:r.source,ctx,cache:new Map(),shards:new Map(),snapshot:d.catalogSha+':'+d.manifestSha};
 }
 async function database(session,sido,prepare){const cache=session.cache,key=sido||'*';if(cache.has(key))return cache.get(key);
  const task=(async()=>{const {d,ctx}=session,targets=sido?d.regions.filter(x=>x.sido===sido):d.regions;assert(targets.length,'선택 지역 없음');
   async function shard(x){if(session.shards.has(x.sido))return session.shards.get(x.sido);const p=(async()=>{const {data:a}=await asset(ctx,x.path,x.sha256,x.bytes);assert(a.schema===1&&a.sido===x.sido&&a.manifestSha===d.manifestSha&&a.catalogSha===d.catalogSha&&JSON.stringify(a.months)===JSON.stringify(d.months)&&JSON.stringify(a.windows)===JSON.stringify(d.windows)&&a.entries?.length===x.total&&a.matches?.length===x.total&&a.entries.every(e=>e[1]===x.sido),'지역 상세 범위 오류');return a})();session.shards.set(x.sido,p);p.catch(()=>session.shards.delete(x.sido));return p}
   let parts=[];for(let i=0;i<targets.length;i+=4)parts.push(...await Promise.all(targets.slice(i,i+4).map(shard)));
   const entries=parts.flatMap(x=>x.entries),matches=parts.flatMap(x=>x.matches),buckets=Object.assign({},...parts.map(x=>x.buckets));assert(new Set(entries.map(e=>e[0])).size===entries.length,'지역 중복 단지 오류');
   return prepare({schema:1,total:entries.length,entries,months:d.months,buckets},{schema:1,catalogSha:d.catalogSha,manifestSha:d.manifestSha,windows:d.windows,entries:matches})
  })();cache.set(key,task);task.catch(()=>cache.delete(key));return task;
 }
 return {open,directory,database,asset,hash};
}
return {create,DIR,BOUND};
});
