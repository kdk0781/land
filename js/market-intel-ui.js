/* Separate regional analysis surface, no writes to collection or existing user storage. */
(()=>{
'use strict';
const root=document.getElementById('market-intelligence');if(!root)return;
const C=MarketIntel,compact=root.dataset.marketMode==='compact',rawBase='https://raw.githubusercontent.com/kdk0781/land/',path='apt-index/market.json';
const MAX=32*1024*1024,shaRE=/^[0-9a-f]{64}$/,commitRE=/^[0-9a-f]{40}$/;
let data,source='',loading=false,lastReport='',lastRows=[],lastComparison;
const fmt=n=>Number.isFinite(n)?n.toLocaleString('ko-KR',{maximumFractionDigits:0}):'—';
const change=n=>Number.isFinite(n)?(n>0?'+':'')+n.toFixed(1)+'%':'—';
const price=n=>Number.isFinite(n)?n.toLocaleString('ko-KR',{maximumFractionDigits:1})+'만원/㎡':'—';
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
const get=id=>root.querySelector('#'+id);
const note='실거래 신고 시차·정정 및 면적·단지 구성에 따른 변동이 있습니다. 거래 가격 지수·향후 예측·개별 매물 감정가가 아닙니다.';
const areas=['전체 면적','60㎡ 미만','60~85㎡','85㎡ 초과'];
const periods=n=>n===1?'직전 1개월':'최근 3개월';
root.innerHTML=compact?
 '<div class="mi-head"><div><h2>MARKET INTELLIGENCE · 지역 시장 흐름</h2><p class="mi-muted">선택 지역의 마감 계약월 가격·거래량 · 주간 날짜/단지 조건과 별개</p></div><a class="mi-button" id="mi-deep-link" href="lab.html#market-intelligence">정밀 분석 및 보고서 →</a></div><p id="mi-live" class="mi-muted" role="status">시장 자료 확인 중…</p><div id="mi-cards" class="mi-cards"></div>':
 '<div class="mi-head"><div><h2>MARKET INTELLIGENCE</h2><p class="mi-muted">지역별 매매·전세 흐름 및 중개업무용 브리핑</p></div><button type="button" id="mi-load">자료 갱신</button></div><p id="mi-live" role="status" aria-live="polite" class="mi-muted">시장 자료 확인 중…</p><div id="mi-content" hidden>'+
 '<div class="mi-filters"><label>시·도<select id="mi-sido"></select></label><label>시·군·구<select id="mi-gu"></select></label><label>전용면적<select id="mi-area"><option value="all">전체 면적</option><option value="small">60㎡ 미만</option><option value="mid">60~85㎡</option><option value="large">85㎡ 초과</option></select></label><label>추세 비교<select id="mi-period"><option value="3">최근 3개월 vs 이전 3개월</option><option value="1">최근 1개월 vs 이전 1개월</option><option value="6">최근 6개월 vs 이전 6개월</option><option value="12">최근 12개월 vs 이전 12개월</option></select></label><label>월별 표시<select id="mi-history"><option value="12">최근 12개월</option><option value="6">최근 6개월</option><option value="36">전체 공개 기간</option></select></label></div>'+
 '<p id="mi-period-note" class="mi-muted"></p><div id="mi-cards" class="mi-cards"></div><p id="mi-explain" class="mi-notice"></p>'+
 '<div class="mi-subhead"><h3>월별 가격·거래량 흐름</h3><span class="mi-muted">당월은 잠정 표시</span></div><div class="mi-scroll"><table><thead><tr><th>계약월</th><th>매매 건수</th><th>매매 만원/㎡</th><th>전세 계약 수</th><th>전세 만원/㎡</th><th>원본 확인</th></tr></thead><tbody id="mi-timeline"></tbody></table></div>'+
 '<div class="mi-subhead"><h3>지역별 추세 비교</h3><span id="mi-rank-count" class="mi-muted"></span></div><div class="mi-rank-controls"><label>지역 검색<input type="search" id="mi-search" placeholder="시·군·구 또는 시·도"></label><label>정렬<select id="mi-sort"><option value="volume">매매 거래량순</option><option value="up">매매 상승률순</option><option value="down">매매 하락률순</option><option value="rent">전세 변동률순</option><option value="name">지역명순</option></select></label></div><div class="mi-scroll"><table><thead><tr><th>지역 (선택)</th><th>매매 흐름</th><th>매매 가격 변화</th><th>매매 거래량 변화</th><th>전세 가격 변화</th><th>전세 계약 변화</th></tr></thead><tbody id="mi-ranking"></tbody></table></div><button type="button" id="mi-more" hidden>지역 더 보기</button>'+
 '<section class="mi-brief" id="mi-brief"><div class="mi-subhead"><h3>중개업무용 지역 시세 브리핑</h3></div><div class="mi-filters mi-no-print"><label>중개사무소 (선택)<input id="mi-office" maxlength="80" placeholder="사무소명"></label><label>작성자 (선택)<input id="mi-author" maxlength="60" placeholder="담당자명"></label></div><div class="mi-actions mi-no-print"><button type="button" id="mi-copy">브리핑 복사</button><button type="button" id="mi-csv">지역 비교 CSV</button><button type="button" id="mi-print">인쇄 / PDF 저장</button></div><pre id="mi-report"></pre></section>'+
 '<details class="mi-method"><summary>분석 기준 및 유의사항</summary><p>해제되지 않은 정상 매매만 집계(해제 여부 미확인 제외). 매매는 거래별 전용㎡당 가격의 월별 중위가를 기간 내 단순 평균합니다. 전세는 지번 확인·면적 정상인 독립 계약의 전용㎡당 보증금 월별 평균을 계약 수로 가중 평균합니다. 가격 변화 ±2% 이상을 상승·하락, 그 미만을 보합으로 분류하며 거래 건수 ±10% 이상을 증감으로 표시합니다. 비교 기간의 매월 전국 수집·원본 검증 완료 및 각 지역 서비스 표본 5건 이상, 같은 지역 범위가 필요합니다. 수집 대기·행정구역 경계 변경·신고 중인 당월은 비교에서 제외합니다.</p></details></div>';
const liveEl=get('mi-live');
async function bytes(url,immutable=false){
 const r=await fetch(url,{cache:immutable?'default':'no-store',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(30000)});
 if(!r.ok)throw Error('HTTP '+r.status+' · '+url.split('?')[0].split('/').at(-1));
 const buffer=await r.arrayBuffer();if(!buffer.byteLength||buffer.byteLength>MAX)throw Error('자료 크기 오류');return buffer;
}
const parse=b=>JSON.parse(new TextDecoder().decode(b));
async function hash(b){if(!globalThis.crypto?.subtle)throw Error('SHA-256 미지원');return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join('')}
async function load(){
 if(loading)return;loading=true;data=null;lastReport='';lastRows=[];if(!compact){get('mi-load').disabled=true;get('mi-content').hidden=true}
 get('mi-cards').replaceChildren();liveEl.textContent='현재 공개 자료와 시장 인덱스 해시 확인 중…';
 const q='?mi='+Date.now();
 try{
  const mr=await bytes('../manifest.json'+q),manifest=parse(mr),ms=await hash(mr);
  let p;
  try{
   const marker=parse(await bytes('../deploy_status.json'+q)),record=marker.files?.[path];
   if(marker.state!=='artifact-verified'||marker.version!=='3.1'||marker.files?.['manifest.json']?.sha256!==ms||!shaRE.test(record?.sha256)||!shaRE.test(marker.files?.['apt-index/catalog.json']?.sha256))throw Error('현재 배포 식별 자료 불일치');
   const b=await bytes('../'+path+q);
   if(await hash(b)!==record.sha256||b.byteLength!==record.bytes)throw Error('시장 인덱스 해시 불일치');
   p=parse(b);if(p.manifestSha!==ms||p.catalogSha!==marker.files['apt-index/catalog.json'].sha256)throw Error('시장 원본 불일치');
   data=C.prepare(p,manifest);source='Pages 공개 경로';
  }catch(main){
   const release=parse(await bytes(rawBase+'realdash-index/release.json'+q));
   if(release.kind!=='realdash-index'||release.schema!==1||release.manifestSha!==ms||!shaRE.test(release.marketSha)||!shaRE.test(release.catalogSha)||!commitRE.test(release.commit))throw Error('공개 경로 '+main.message+' · 일치하는 시장 복구본 없음');
   const b=await bytes(rawBase+release.commit+'/'+path,true);
   if(await hash(b)!==release.marketSha)throw Error('시장 복구본 해시 불일치');
   p=parse(b);if(p.manifestSha!==ms||p.catalogSha!==release.catalogSha)throw Error('복구본 원본 불일치');
   data=C.prepare(p,manifest);source='독립 복구 경로';
  }
  liveEl.textContent=source+' · '+C.fmtMonth(data.ys[0])+' ~ '+C.fmtMonth(data.ys.at(-1))+' · 원본 버전 일치';
  if(compact){renderCompact();return}
  const qp=new URLSearchParams(location.search),oldS=get('mi-sido').value||qp.get('mi_sido')||'',oldG=get('mi-gu').value||qp.get('mi_gu')||'';
  options('mi-sido',[...data.map.values()].filter(r=>r.sido&&!r.gu).map(x=>x.sido),'전국',oldS);
  cities(oldG);if(!root.dataset.queryApplied){const area=qp.get('mi_area'),period=qp.get('mi_period');if(C.bands.includes(area))get('mi-area').value=area;if(['1','3','6','12'].includes(period))get('mi-period').value=period;root.dataset.queryApplied='true'}get('mi-content').hidden=false;render();
 }catch(e){liveEl.textContent='시장 자료 확인 실패: '+e.message+' · 기존 MARKET LAB 및 DATA GUARD는 계속 이용할 수 있습니다.'}
 finally{loading=false;if(!compact)get('mi-load').disabled=false}
}
function renderCompact(){if(!data)return;const sido=document.getElementById('sido')?.value||'',gu=document.getElementById('gu')?.value||'',region=data.map.get(C.key(sido,gu))||data.map.get(C.key(sido,''))||data.map.get(C.key('','')),r=C.compare(data,region,C.closedEnd(data),3,'all');cards(r);liveEl.textContent=source+' · '+region.label+' · '+rangeText(r.recent)+' vs '+rangeText(r.prior);const p=new URLSearchParams({mi_sido:region.sido,mi_gu:region.gu});get('mi-deep-link').href='lab.html?'+p.toString()+'#market-intelligence'}
function options(id,values,placeholder,selected=''){const s=get(id);s.replaceChildren(new Option(placeholder,''),...values.sort((a,b)=>a.localeCompare(b,'ko')).map(x=>new Option(x,x)));s.value=values.includes(selected)?selected:''}
function cities(selected=''){const s=get('mi-sido').value;options('mi-gu',[...data.map.values()].filter(r=>r.sido===s&&r.gu).map(r=>r.gu),'전체',selected);get('mi-gu').disabled=!s}
const rangeText=rs=>C.fmtMonth(rs[0].ym)+(rs.length>1?' ~ '+C.fmtMonth(rs.at(-1).ym):'');
function card(label,value,sub,cls=''){const card=el('article',undefined,'mi-card');card.append(el('span',label,'mi-muted'),el('strong',value,cls),el('small',sub,'mi-muted'));return card}
function cls(v){return !Number.isFinite(v)?'':v>0?'mi-up':v<0?'mi-down':''}
function cards(r){
 get('mi-cards').replaceChildren(
 card('매매 시장 흐름',r.direction,r.activity+' · '+(r.trade.ok?'비교 가능':r.trade.reason),r.direction==='상승'?'mi-up':r.direction==='하락'?'mi-down':''),
 card('매매 가격 변화',change(r.trade.price),r.trade.a.ok?price(r.trade.a.value)+' · '+fmt(r.trade.a.count)+'건':'비교 표본 부족',cls(r.trade.price)),
 card('매매 거래량 변화',change(r.trade.volume),r.trade.a.ok?fmt(r.trade.a.count)+'건 · 이전 '+(r.trade.b.ok?fmt(r.trade.b.count):'—')+'건':'비교 표본 부족',cls(r.trade.volume)),
 card('전세 보증금 변화',change(r.rent.price),r.rent.a.ok?price(r.rent.a.value)+' · '+fmt(r.rent.a.count)+'건':'비교 표본 부족',cls(r.rent.price)),
 card('전세 계약량 변화',change(r.rent.volume),r.rent.a.ok?fmt(r.rent.a.count)+'건 · 이전 '+(r.rent.b.ok?fmt(r.rent.b.count):'—')+'건':'비교 표본 부족',cls(r.rent.volume))
 );
}
function row(tbody,values){const tr=el('tr');values.forEach(v=>{const td=el('td');if(v instanceof Node)td.append(v);else td.textContent=v;tr.append(td)});tbody.append(tr)}
function render(){
 if(!data)return;const r=data.map.get(C.key(get('mi-sido').value,get('mi-gu').value)),area=get('mi-area').value,n=Number(get('mi-period').value),end=C.closedEnd(data);
 if(!r||!data.ys.some(y=>y<=end)){get('mi-period-note').textContent='마감 계약월이 없어 기간 비교가 불가능합니다.';return}
 const v=C.compare(data,r,end,n,area);lastComparison=v;
 cards(v);get('mi-period-note').textContent=r.label+' · '+areas[C.bands.indexOf(area)]+' · '+rangeText(v.recent)+' / '+rangeText(v.prior)+' · 당월 제외';
 get('mi-explain').textContent=(v.trade.ok?'매매 '+v.direction+' · '+v.activity:'매매 판단 보류: '+v.trade.reason)+' / '+(v.rent.ok?'전세 가격 '+change(v.rent.price):'전세 판단 보류: '+v.rent.reason)+' · '+note;
 const rows=data.ys.slice(-Number(get('mi-history').value)).map(ym=>C.sample(data,r,ym,area)),max=Math.max(1,...rows.filter(x=>x.tradeOK).map(x=>x.n||0)),tb=get('mi-timeline');tb.replaceChildren();
 for(const x of rows){
  const vol=el('div',undefined,'mi-volume'),bar=el('span');bar.style.width=(x.tradeOK?Math.max(0,100*x.n/max):0)+'%';vol.append(el('b',x.tradeOK?fmt(x.n):'—'),bar);
  row(tb,[C.fmtMonth(x.ym)+(x.ym>=C.current()?' (잠정)':''),vol,x.tradeOK?price(x.price):'—',x.rentOK?fmt(x.rentN):'—',x.rentOK?price(x.rent):'—',(x.tradeOK?'매매 완료':'매매 대기')+' · '+(x.rentOK?'전세 완료':'전세 대기')])
 }
 renderRanking(v);report();
}
let limit=30;
function renderRanking(v=lastComparison){
 if(!v)return;const s=v.r.sido,query=get('mi-search').value.trim().toLowerCase(),mode=get('mi-sort').value;
 let list=[...data.map.values()].filter(r=>s?r.sido===s&&r.gu:r.sido&&!r.gu).filter(r=>r.label.toLowerCase().includes(query)).map(r=>C.compare(data,r,v.end,v.n,v.area));
 const metric=x=>mode==='up'?x.trade.price:mode==='down'?(Number.isFinite(x.trade.price)?-x.trade.price:null):mode==='rent'?x.rent.price:x.trade.a.ok?x.trade.a.count:null;
 list.sort((a,b)=>mode==='name'?a.r.label.localeCompare(b.r.label,'ko'):(Number.isFinite(metric(b))?metric(b):-Infinity)-(Number.isFinite(metric(a))?metric(a):-Infinity)||a.r.label.localeCompare(b.r.label,'ko'));
 lastRows=list;const tb=get('mi-ranking');tb.replaceChildren();get('mi-rank-count').textContent=fmt(list.length)+'개 지역';
 for(const x of list.slice(0,limit)){const b=el('button',x.r.label,'mi-region-button');b.type='button';b.onclick=()=>{get('mi-sido').value=x.r.sido;cities(x.r.gu);limit=30;render()};row(tb,[b,el('span',x.direction+(x.trade.ok?' · '+x.activity:' ('+x.trade.reason+')'),x.direction==='상승'?'mi-up':x.direction==='하락'?'mi-down':''),el('span',change(x.trade.price),cls(x.trade.price)),change(x.trade.volume),el('span',change(x.rent.price),cls(x.rent.price)),change(x.rent.volume)])}
 if(!list.length)row(tb,['조건에 맞는 지역 없음','—','—','—','—','—']);get('mi-more').hidden=list.length<=limit;
}
function report(){
 const v=lastComparison;if(!v)return;
 const renderSide=(label,x)=>x.ok?label+': 가격 '+price(x.a.value)+' ('+change(x.price)+'), '+fmt(x.a.count)+'건 ('+change(x.volume)+'), 이전 '+price(x.b.value)+' / '+fmt(x.b.count)+'건':label+': 판단 보류 ('+x.reason+')';
 lastReport=['지역 실거래 시장 브리핑',v.r.label+' · '+areas[C.bands.indexOf(v.area)],'작성: '+new Date().toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}),[get('mi-office').value.trim(),get('mi-author').value.trim()].filter(Boolean).join(' · '),'최근 비교: '+rangeText(v.recent)+' / 이전: '+rangeText(v.prior),renderSide('매매',v.trade),renderSide('전세',v.rent),'매매 흐름: '+v.direction+' · '+v.activity,'산출: 매매 월별 ㎡당 중위가 단순 평균 / 전세 ㎡당 보증금 계약수 가중 평균, 월별 5건 이상, 검증 완료 및 같은 지역 범위만 비교.','전세는 지번 확인 및 면적 정상 독립 계약 기준. 매매 해제 및 해제 여부 미확인 제외.',note,'출처: 국토교통부 실거래 공개자료 · RealDash / 자료 '+source].filter(Boolean).join('\n');
 get('mi-report').textContent=lastReport;
}
if(!compact){
 get('mi-load').onclick=load;get('mi-sido').onchange=()=>{cities();limit=30;render()};for(const id of ['mi-gu','mi-area','mi-period','mi-history'])get(id).onchange=()=>{limit=30;render()};
 get('mi-search').oninput=get('mi-sort').onchange=()=>{limit=30;renderRanking()};get('mi-more').onclick=()=>{limit+=30;renderRanking()};
 get('mi-office').oninput=get('mi-author').oninput=report;
 get('mi-copy').onclick=async()=>{if(!lastReport)return;try{await navigator.clipboard.writeText(lastReport);liveEl.textContent='브리핑 복사 완료 · '+source}catch{prompt('브리핑 텍스트를 복사하세요.',lastReport)}};
 get('mi-print').onclick=()=>{if(!lastReport)return;document.body.classList.add('mi-printing');try{window.print()}finally{document.body.classList.remove('mi-printing')}};
 get('mi-csv').onclick=()=>{if(!lastComparison)return;const v=lastComparison,rows=[['지역','면적','최근 기간','이전 기간','매매 방향','매매 가격 변화(%)','매매 거래량 변화(%)','매매 기간 평균(만원/㎡)','매매 건수','전세 가격 변화(%)','전세 계약량 변화(%)','전세 기간 평균(만원/㎡)','전세 계약 수','매매 비교 상태','전세 비교 상태'],...(lastRows.map(x=>[x.r.label,areas[C.bands.indexOf(v.area)],rangeText(v.recent),rangeText(v.prior),x.direction,x.trade.price,x.trade.volume,x.trade.ok?x.trade.a.value:null,x.trade.ok?x.trade.a.count:null,x.rent.price,x.rent.volume,x.rent.ok?x.rent.a.value:null,x.rent.ok?x.rent.a.count:null,x.trade.ok?'완료':x.trade.reason,x.rent.ok?'완료':x.rent.reason]))];const url=URL.createObjectURL(new Blob(['\ufeff',rows.map(r=>r.map(C.csv).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));const a=el('a');a.href=url;a.download='RealDash_지역시장_'+v.end+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
}else{
 for(const id of ['sido','gu','run'])document.getElementById(id)?.addEventListener(id==='run'?'click':'change',()=>{if(data)renderCompact()});
 if(document.documentElement.dataset.view==='guard'){
 // DATA GUARD remains independent; load only when LAND SIGNAL is actually opened.
 window.addEventListener('hashchange',()=>{if(location.hash!=='#data-guard'&&!data)load()});return;
 }
}
load();
})();
