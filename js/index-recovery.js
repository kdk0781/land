/* Pages-first public index loader. Immutable fallback is restricted to this
 * public repository, never sends favorites, search terms, or API credentials. */
(function(root,factory){
 const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.IndexRecovery=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const SHA=/^[0-9a-f]{64}$/, COMMIT=/^[0-9a-f]{40}$/, SHARD=/^detail-[0-9a-f]{3}-([0-9a-f]{16})\.json$/,MAX=32*1024*1024;
const RAW='https://raw.githubusercontent.com/kdk0781/land/';
const parse=b=>JSON.parse(new TextDecoder().decode(b));
const assert=(x,msg)=>{if(!x)throw Error(msg)};
const months=m=>{assert(m?.schema===2&&Array.isArray(m.months)&&m.months.length,'공개 manifest 형식 오류');return [...m.months].sort((a,b)=>a.month-b.month).map(x=>[x.month,x.source,x.hash])};
function match(c,m){
 assert(c?.schema===1&&Array.isArray(c.months)&&c.months.length&&c.total>0,'단지 목록 형식 오류');
 assert(Array.isArray(c.entries)&&c.entries.length===c.total&&c.entries.every(e=>Array.isArray(e)&&Array.isArray(e[8])&&e[8].length&&e[8].every(a=>typeof a==='number'&&Number.isFinite(a)&&a>0&&a<10000)),'단지 목록 면적 형식 오류');
 assert(JSON.stringify(c.months.map(x=>[x[0],x[1],x[4]]))===JSON.stringify(months(m)),'공개 실거래 자료와 단지 인덱스 버전 불일치');
}
function create({fetcher=(...a)=>fetch(...a),cryptoProvider=globalThis.crypto,validateCatalog=()=>{},rawBase=RAW,cacheProvider=globalThis.caches}={}){
 const contexts=new WeakMap();
 const stamp=()=>String(Date.now());
 async function bytes(url,immutable=false){
  const res=await fetcher(url,{cache:immutable?'default':'no-store',signal:AbortSignal.timeout(30000),credentials:'omit',referrerPolicy:'no-referrer'});
  if(!res.ok)throw Error('HTTP '+res.status+' · '+url.split('?')[0].split('/').at(-1));
  const size=Number(res.headers?.get('content-length')||0);assert(size<=MAX,'공개 파일 크기 초과');
  const raw=new Uint8Array(await res.arrayBuffer());assert(raw.length&&raw.length<=MAX,'공개 파일 크기 오류');return raw;
 }
 async function hash(raw){
  assert(cryptoProvider?.subtle,'브라우저 SHA-256 검사 미지원');
  return [...new Uint8Array(await cryptoProvider.subtle.digest('SHA-256',raw))].map(v=>v.toString(16).padStart(2,'0')).join('');
 }
 async function verifiedBytes(url,expected,immutable=true){
  assert(/^[a-f0-9]{16}$|^[a-f0-9]{64}$/.test(expected||''),'공개 파일 해시 없음');
  const key='https://kdk0781.github.io/land/.rd-public-cache/'+expected;let store=null;
  const valid=async raw=>raw.length>0&&raw.length<=MAX&&(await hash(raw)).startsWith(expected);
  try{store=await cacheProvider?.open('realdash-index-v351');const hit=await store?.match(key);if(hit){const raw=new Uint8Array(await hit.arrayBuffer());if(await valid(raw))return raw;await store.delete(key)}}catch{}
  const raw=await bytes(url,immutable);assert(await valid(raw),'공개 파일 해시 불일치');
  try{if(store){await store.put(key,new Response(raw));const keys=await store.keys();for(const old of keys.slice(0,Math.max(0,keys.length-30)))await store.delete(old)}}catch{}
  return raw;
 }
 async function release(manifestRaw,manifest){
  const r=parse(await bytes(rawBase+'realdash-index/release.json?rd='+stamp()));
  assert(r?.schema===1&&r.kind==='realdash-index'&&COMMIT.test(r.commit)&&SHA.test(r.manifestSha)&&SHA.test(r.catalogSha),'복구 포인터 형식 오류');
  assert(await hash(manifestRaw)===r.manifestSha,'백업 자료와 현재 공개 manifest 불일치');
  const base=rawBase+r.commit+'/';
  const backupManifest=await verifiedBytes(base+'manifest.json',r.manifestSha);
  assert(await hash(backupManifest)===r.manifestSha,'백업 manifest 해시 불일치');
  const raw=await verifiedBytes(base+'apt-index/catalog.json',r.catalogSha).catch(e=>{if(e.message.includes('해시 불일치'))throw Error('백업 단지 목록 해시 불일치');throw e});
  assert(await hash(raw)===r.catalogSha,'백업 단지 목록 해시 불일치');
  const c=parse(raw);match(c,manifest);validateCatalog(c);
  assert(c.total===r.total&&Object.keys(c.buckets).length===r.shardCount,'백업 단지 수 불일치');
  return {catalog:c,base:base+'apt-index/',release:r,catalogRaw:raw};
 }
 async function catalog(){
  // Never analyze a backup belonging to a different market snapshot.
  const manifestRaw=await bytes('../manifest.json?rd='+stamp()),manifest=parse(manifestRaw);
  let first;
  try{
   let catalogRaw,sha=null;try{const marker=parse(await bytes('../deploy_status.json?rd='+stamp()));
   if(marker.state==='artifact-verified'&&marker.files?.['manifest.json']?.sha256===await hash(manifestRaw)&&SHA.test(marker.files?.['apt-index/catalog.json']?.sha256||''))sha=marker.files['apt-index/catalog.json'].sha256;
   }catch{}
   catalogRaw=sha?await verifiedBytes('../apt-index/catalog.json?sha='+sha,sha):await bytes('../apt-index/catalog.json?rd='+stamp());
   const c=parse(catalogRaw);
   match(c,manifest);validateCatalog(c);contexts.set(c,{manifestRaw,manifest,catalogRaw,source:'pages',base:'../apt-index/'});return c;
  }catch(e){first=e;}
  try{
   const b=await release(manifestRaw,manifest);
   contexts.set(b.catalog,{manifestRaw,manifest,catalogRaw:b.catalogRaw,source:'backup',base:b.base,backup:b});return b.catalog;
  }catch(e){throw Error('본 경로 '+first.message+' / 복구 경로 '+e.message)}
 }
 async function detail(path,c){
  const m=SHARD.exec(path),ctx=contexts.get(c);
  assert(m&&ctx&&Object.values(c.buckets).includes(path),'상세 파일 참조 오류');
  async function read(base,immutable){
   const raw=await verifiedBytes(base+path,m[1],immutable);
   assert((await hash(raw)).slice(0,16)===m[1],'거래 파일 해시 불일치');
   const d=parse(raw);assert(d?.schema===1&&d.units&&typeof d.units==='object','자료 형식 오류');return d;
  }
  if(ctx.source==='backup')return read(ctx.base,true);
  try{return await read(ctx.base,true)}catch(first){
   // Coalesce parallel shard failures; a validated backup may serve ONLY
   // the exact content-addressed shard referenced by the current catalog.
   try{
    if(!ctx.backupPromise){ctx.backupPromise=release(ctx.manifestRaw,ctx.manifest);ctx.backupPromise.catch(()=>{ctx.backupPromise=null})}
    const b=await ctx.backupPromise;
    assert(Object.values(b.catalog.buckets).includes(path),'백업 상세 파일 버전 불일치');
    return await read(b.base,true);
   }catch(e){throw Error('본 경로 '+first.message+' / 복구 경로 '+e.message)}
  }
 }
 async function matchIndex(c){
  const ctx=contexts.get(c);assert(ctx,'단지 목록 확인 필요');
  const catSha=await hash(ctx.catalogRaw),manifestSha=await hash(ctx.manifestRaw);
  async function read(base,recordHash,immutable){
   assert(SHA.test(recordHash||''),'추천 인덱스 공개 해시 없음');
   const raw=await verifiedBytes(base+'match.json'+(immutable?'':'?sha='+recordHash),recordHash,immutable);
   assert(await hash(raw)===recordHash,'추천 인덱스 해시 불일치');
   const d=parse(raw);assert(d.schema===1&&d.catalogSha===catSha&&d.manifestSha===manifestSha,'추천 인덱스 버전 불일치');
   return d;
  }
  if(ctx.source==='backup')return read(ctx.base,ctx.backup.release.matchSha,true);
  try{
   const marker=parse(await bytes('../deploy_status.json?rd='+stamp()));
   assert(marker.state==='artifact-verified'&&marker.files?.['apt-index/catalog.json']?.sha256===catSha&&marker.files?.['manifest.json']?.sha256===manifestSha,'배포 자료 버전 불일치');
   return await read(ctx.base,marker.files?.['apt-index/match.json']?.sha256,false);
  }catch(first){
   try{const backup=await release(ctx.manifestRaw,ctx.manifest);assert(backup.release.catalogSha===catSha,'추천 백업 목록 버전 불일치');return await read(backup.base,backup.release.matchSha,true)}
   catch(e){throw Error('추천 공개 '+first.message+' / 복구 '+e.message)}
  }
 }
 return {catalog,detail,matchIndex,source:c=>contexts.get(c)?.source||'unknown'};
}
function sanitizationText(c){
 const t=c?.sanitization?.totals;
 if(!t||!Number.isInteger(t.salesExcluded)||!Number.isInteger(t.rentExcluded)||t.salesExcluded<0||t.rentExcluded<0)return ' · 면적 검증 보고서 미확인';
 if(!t.salesExcluded&&!t.rentExcluded)return ' · 면적 분석 제외 0건';
 return ' · 비정상 면적 분석 제외: 매매 '+t.salesExcluded.toLocaleString('ko-KR')+'건 / 전세 '+t.rentExcluded.toLocaleString('ko-KR')+'건 (원본 보존)';
}
return {create,match,sanitizationText};
});
