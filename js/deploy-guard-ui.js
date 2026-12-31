/* Independent public delivery check. Never writes collection data or indicates API completeness. */
'use strict';
(()=>{
const result=document.getElementById('deploy-guard-result'),meta=document.getElementById('deploy-guard-meta'),button=document.getElementById('deploy-guard-check');
if(!result||!meta||!button)return;
let busy=false,started=false;
const hex=/^[a-f0-9]{64}$/,safePath=/^apt-index\/detail-[a-f0-9]{3}-[a-f0-9]{16}\.json$/;
async function get(path){const res=await fetch('../'+path+'?rdguard='+Date.now(),{cache:'no-store',signal:AbortSignal.timeout(30000)});if(!res.ok)throw Error('HTTP '+res.status+' · '+path);return new Uint8Array(await res.arrayBuffer())}
const json=bytes=>JSON.parse(new TextDecoder().decode(bytes));
async function verify(path,rec){if(!rec||!hex.test(rec.sha256)||!Number.isInteger(rec.bytes)||rec.bytes<1)throw Error('배포 파일 정보 오류: '+path);const raw=await get(path);if(raw.byteLength!==rec.bytes)throw Error('파일 크기 불일치: '+path);if(!globalThis.crypto?.subtle)throw Error('브라우저 SHA-256 검사 미지원');const hash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',raw))].map(x=>x.toString(16).padStart(2,'0')).join('');if(hash!==rec.sha256)throw Error('파일 해시 불일치: '+path);return raw}
async function run(){
 if(busy)return;started=true;busy=true;button.disabled=true;result.textContent='단지 목록과 상세 파일 공개 상태 확인 중…';meta.textContent='';
 try{
 const markerBytes=await get('deploy_status.json'),m=json(markerBytes);
 if(m.schema!==1||m.version!=='3.1'||m.state!=='artifact-verified'||!Number.isInteger(m.total)||m.total<=0||!m.files||!m.shards)throw Error('현재 버전의 배포 식별 파일이 없습니다.');
 const c=json(await verify('apt-index/catalog.json',m.files['apt-index/catalog.json']));
 if(c.schema!==1||c.total!==m.total||!Array.isArray(c.entries)||c.entries.length!==c.total||!c.buckets||Object.keys(c.buckets).length!==m.shardCount||Object.keys(m.shards).length!==m.shardCount)throw Error('단지 목록 형식 또는 개수 불일치');
 const paths=Object.values(c.buckets).map(f=>'apt-index/'+f);
 if(new Set(paths).size!==paths.length||paths.some(p=>!safePath.test(p)||!m.shards[p]))throw Error('상세 파일 참조 오류');
 const path=paths[Math.floor(paths.length/2)],shard=json(await verify(path,m.shards[path]));
 if(shard.schema!==1||!shard.units||!Object.keys(shard.units).length)throw Error('상세 파일 내용 오류');
 await verify('manifest.json',m.files['manifest.json']);
 await Promise.all(['js/apt.html','js/my.html','js/my-ui.js','js/apt-ui.js','js/map.html','js/map-core.js','js/map-ui.js','css/map-intel.css','css/smart-map.css','js/smart-map-core.js','js/smart-map-ui.js','js/smart-map-config.js'].map(p=>verify(p,m.files[p])));
 await verify('apt-index/market.json',m.files['apt-index/market.json']);
 if(m.files['apt-index/match.json']){await Promise.all(['apt-index/match.json','js/match.html','js/match-core.js','js/match-ui.js','css/match.css'].map(p=>verify(p,m.files[p])))}else throw Error('SMART MATCH 배포 인덱스 없음');
 const directory=json(await verify('apt-index/match-regions.json',m.files['apt-index/match-regions.json']));
 if(directory.total!==m.total||!Array.isArray(directory.regions)||!directory.regions.length||directory.regions.reduce((n,r)=>n+r.total,0)!==m.total)throw Error('시·도별 인덱스 목록 오류');
 const rp=directory.regions[Math.floor(directory.regions.length/2)].path;
 if(!/^apt-index\/match-region-[a-f0-9]{16}\.json$/.test(rp))throw Error('시·도별 인덱스 경로 오류');
 await verify(rp,m.files[rp]);
 const boundary=json(await verify('smart-map/boundaries.json',m.files['smart-map/boundaries.json']));
 if(boundary.schema!==1||!['ready','unavailable'].includes(boundary.state))throw Error('행정경계 상태 오류');
 const again=await get('deploy_status.json');
 if(new TextDecoder().decode(again)!==new TextDecoder().decode(markerBytes))throw Error('검사 중 다른 배포가 공개됐습니다.');
 result.textContent='공개 배포 검사 통과 · 단지 '+m.total.toLocaleString('ko-KR')+'개 · 상세 '+m.shardCount+'개 중 1개 표본 및 주요 화면 확인 · 지역 시장 인덱스 정상 · 시·도별 '+directory.regions.length+'개 목록 및 1개 표본 · '+(boundary.state==='ready'?'행정경계 파일 확인':'행정경계 준비 대기 (대표 지도 유지)');
 meta.textContent='빌드 시각 '+new Date(m.builtAt).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})+' · 실행 ID '+m.runId+' · 전체 상세 파일은 Actions에서 배포 전 검증합니다.'+IndexRecovery.sanitizationText(c);
 }catch(e){
 const reason=e.message;
 try{
 const loader=IndexRecovery.create({validateCatalog:AptInsight.prepare}),c=await loader.catalog();
 const path=Object.values(c.buckets)[Math.floor(Object.keys(c.buckets).length/2)];
 await loader.detail(path,c);
 let regional='지역별 인덱스 확인 필요',boundary='행정경계 확인 필요';
 try{const L=RegionIndex.create(),ctx=await L.open(),d=await L.directory(ctx);regional='시·도별 '+d.d.regions.length+'개 목록 확인';try{const b=await L.asset(ctx,RegionIndex.BOUND);boundary=b.data.state==='ready'?'행정경계 백업/공개 확인':'행정경계 준비 대기'}catch{}}catch{}
 const via=loader.source(c)==='backup'?'독립 복구 경로':'단지 공개 경로';
 result.textContent='Pages 전체 배포 확인 필요 · '+via+' 사용 가능 · '+c.total.toLocaleString('ko-KR')+'개 단지';
 meta.textContent='본 경로 오류: '+reason+' · 현재 공개 manifest와 목록 일치 및 상세 1개 표본 확인. '+regional+' · '+boundary+' · 단지 분석 이용 가능 상태이며 Pages 전체 복구 완료는 아닙니다.'+IndexRecovery.sanitizationText(c);
 }catch(b){result.textContent='배포 확인 필요 · '+reason;meta.textContent='독립 복구 경로도 확인되지 않음: '+b.message+' · 수집·검증률은 별개입니다. Actions의 배포 및 백업 공개 검사 내역을 확인하세요.'}
 }
 finally{busy=false;button.disabled=false}
}
button.addEventListener('click',run);
function route(){if(location.hash==='#data-guard'&&!started)run()}
window.addEventListener('hashchange',route);route();
})();
