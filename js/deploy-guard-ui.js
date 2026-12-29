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
 if(m.schema!==1||m.version!=='2.8.1'||m.state!=='artifact-verified'||!Number.isInteger(m.total)||m.total<=0||!m.files||!m.shards)throw Error('현재 버전의 배포 식별 파일이 없습니다.');
 const c=json(await verify('apt-index/catalog.json',m.files['apt-index/catalog.json']));
 if(c.schema!==1||c.total!==m.total||!Array.isArray(c.entries)||c.entries.length!==c.total||!c.buckets||Object.keys(c.buckets).length!==m.shardCount||Object.keys(m.shards).length!==m.shardCount)throw Error('단지 목록 형식 또는 개수 불일치');
 const paths=Object.values(c.buckets).map(f=>'apt-index/'+f);
 if(new Set(paths).size!==paths.length||paths.some(p=>!safePath.test(p)||!m.shards[p]))throw Error('상세 파일 참조 오류');
 const path=paths[Math.floor(paths.length/2)],shard=json(await verify(path,m.shards[path]));
 if(shard.schema!==1||!shard.units||!Object.keys(shard.units).length)throw Error('상세 파일 내용 오류');
 await verify('manifest.json',m.files['manifest.json']);
 await Promise.all(['js/apt.html','js/my.html','js/my-ui.js','js/apt-ui.js'].map(p=>verify(p,m.files[p])));
 const again=await get('deploy_status.json');
 if(new TextDecoder().decode(again)!==new TextDecoder().decode(markerBytes))throw Error('검사 중 다른 배포가 공개됐습니다.');
 result.textContent='공개 배포 검사 통과 · 단지 '+m.total.toLocaleString('ko-KR')+'개 · 상세 '+m.shardCount+'개 중 1개 표본 및 주요 화면 확인';
 meta.textContent='빌드 시각 '+new Date(m.builtAt).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})+' · 실행 ID '+m.runId+' · 전체 상세 파일은 Actions에서 배포 전 검증합니다.';
 }catch(e){result.textContent='배포 확인 필요 · '+e.message;meta.textContent='기존 매매·전세 수집률과는 별개입니다. GitHub Actions에서 DEPLOY GUARD 실행 기록을 확인하세요. 자동 복구가 요청되더라도 공개 검증이 통과해야 복구 완료입니다.'}
 finally{busy=false;button.disabled=false}
}
button.addEventListener('click',run);
function route(){if(location.hash==='#data-guard'&&!started)run()}
window.addEventListener('hashchange',route);route();
})();
