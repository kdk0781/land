'use strict';
const g=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=n=>Number.isFinite(n)?(n/10000).toFixed(2)+'억':'—';
const amt=n=>Number.isFinite(n)?Math.round(n).toLocaleString()+'만원':'—';
const ymText=n=>String(n).slice(0,4)+'-'+String(n).slice(4,6);
const dateText=d=>ymText(d.ym)+'-'+String(d.day).padStart(2,'0');
const docDate=n=>String(n).replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3');
const monthIdx=m=>Math.floor(m/100)*12+m%100;
const median=a=>{if(!a.length)return NaN;const s=[...a].sort((x,y)=>x-y),i=Math.floor(s.length/2);return s.length%2?s[i]:(s[i-1]+s[i])/2};
const dateNum=d=>d.ym*100+d.day;
const daySort=(a,b)=>dateNum(b)-dateNum(a)||b.price-a.price;
const compound=d=>[d.sido,d.sg,d.dong,d.apt].join('|');
const unit=d=>[compound(d),d.area.toFixed(2)].join('|');
const watchKey='realdash.watch.v2';
let manifest=null,allRows=[],scopeRows=[],filteredRows=[],renderedCount=0,mode='latest',loading=false,loadToken=0,activeFetch=null,historyKey=null;
let watch=[];
try{watch=JSON.parse(localStorage.getItem(watchKey)||'[]');if(!Array.isArray(watch))watch=[];watch=watch.filter(x=>typeof x==='string').slice(0,30)}catch{}
const cache=new Map();
let checking=false,followLatest=true,lastManifestCheck=0,manifestSignature='',lastScopeWarning='',scopeLoadFailed=false;
const kstMonth=()=>Number(new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit'}).format(new Date()).replace('-',''));
function saveWatch(){try{localStorage.setItem(watchKey,JSON.stringify(watch))}catch{}}
function setStatus(text,warn=false){g('data-status').textContent=text;g('data-status').classList.toggle('warn',warn)}
function setLoader(t){g('loader').style.display='flex';document.querySelector('.loader-text').textContent=t}
function hideLoader(){g('loader').style.display='none'}
function updateStickyOffsets(){const h=document.querySelector('.app-header'),s=document.querySelector('.stats-wrap');document.documentElement.style.setProperty('--header-h',h.offsetHeight+'px');document.documentElement.style.setProperty('--stats-top',h.offsetHeight+s.offsetHeight+'px')}
async function getJSON(path,signal){
 const url=new URL(path,location.href);const r=await fetch(url,{cache:'no-store',signal});
 if(!r.ok)throw Error('HTTP '+r.status+' · '+url.pathname.split('/').pop());return r.json()
}
function chooseDefaults(){
 if(!manifest?.months?.length)return;
 const latest=manifest.months.at(-1).month;const from=manifest.months.find(m=>monthIdx(m.month)>=monthIdx(latest)-2)?.month||latest;
 g('date-from').value=ymText(from);g('date-to').value=ymText(latest);
}
function normalizeManifest(m){
 if(m.schema!==2||!Array.isArray(m.months)||!m.months.length)throw Error('데이터 목록 형식 오류');
 m.months.sort((a,b)=>a.month-b.month);return m
}
function updateDateLimits(){
 for(const id of ['date-from','date-to']){g(id).min=ymText(manifest.months[0].month);g(id).max=ymText(Math.max(manifest.months.at(-1).month,kstMonth()))}
}
async function init(){
 setLoader('데이터 목록 확인 중...');
 try{
  manifest=normalizeManifest(await getJSON('manifest.json?check='+Date.now(),AbortSignal.timeout(20000)));
  manifestSignature=JSON.stringify(manifest);lastManifestCheck=Date.now();
  updateDateLimits();chooseDefaults();await loadPeriod()
 }catch(e){hideLoader();setStatus('데이터 목록 로드 실패 · 갱신 버튼으로 재시도',true);g('card-grid').innerHTML='<div class="empty-state"><p>데이터 목록을 읽을 수 없습니다. manifest.json 배포 여부를 확인하세요.</p></div>';console.error(e)}
}
async function refreshManifest(force=false){
 if(checking||loading||(!force&&document.hidden))return;
 // 상세 이력/계산기 사용 중 자동 갱신은 유예합니다.
 if(!force&&document.querySelector('.modal-overlay.open'))return;
 checking=true;
 try{
  if(!manifest){await init();return;}
  const next=normalizeManifest(await getJSON('manifest.json?check='+Date.now(),AbortSignal.timeout(20000)));
  lastManifestCheck=Date.now();
  const sig=JSON.stringify(next);
  if(sig!==manifestSignature||force||scopeLoadFailed){
   manifest=next;manifestSignature=sig;updateDateLimits();
   if(followLatest)chooseDefaults();await loadPeriod();
  }else updateLiveStatus();
 }catch(e){setStatus('갱신 확인 실패 · 이전 로드 자료 유지',true)}
 finally{checking=false}
}
function updateLiveStatus(extra=lastScopeWarning){
 lastScopeWarning=extra;
 if(!manifest)return;
 const latest=manifest.months.at(-1),latestDate=manifest.latestDate?docDate(manifest.latestDate):'—';
 const overdue=latest.month<kstMonth()||!latest.fetchedAt||Date.now()-Date.parse(latest.fetchedAt)>3*3600e3;
 const c=latest.coverage,attempt=manifest.collection;
 const fmt=t=>t?new Date(t).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}):'미확인';
 const coverage=c?' · 이번 달 매매 수집 지역 '+c.fresh+'/'+c.expected+' (보유 '+c.available+') · 전세 '+c.rentAvailable+'/'+c.expected:'';
 const failure=attempt&&attempt.state!=='ok'?' · 최근 수집 '+(attempt.state==='failed'?'실패':'부분 성공'):'';
 const warn=overdue||!!failure||!!extra||(c&&(c.fresh<c.expected||c.rentAvailable<c.expected));
 setStatus('최신 공개 계약일 '+latestDate+' · 데이터 수집 '+fmt(latest.fetchedAt)+coverage+failure+(overdue?' · 최신월 갱신 대기':'')+(extra?' · '+extra:''),!!warn);
 const el=g('live-status');if(el)el.textContent='1시간 수집 예정 · 2분마다 공개자료 확인 · 마지막 확인 '+(lastManifestCheck?new Date(lastManifestCheck).toLocaleTimeString('ko-KR',{timeZone:'Asia/Seoul'}):'—')+' · 최근 수집 시도 '+fmt(attempt?.attemptedAt);
}
function decode(r,source,firstSeen=null){
 if(!Array.isArray(r)||r.length!==15||!Number.isFinite(r[4])||!Number.isFinite(r[8])||r[4]<=0||r[8]<=0)return null;
 const [sido,sg,dong,apt,area,floor,ym,day,price,jPrice,cancel,kind,aptId,jibun,rentCount]=r;
 const pyung=area/3.3058;
 return {sido,sg,dong,apt,area,floor,ym,day,price,jPrice,cancel,kind,aptId,jibun,rentCount,source,firstSeen,pyung:pyung.toFixed(1),pyungPrice:Math.round(price/pyung),gap:price-jPrice,jRatio:jPrice/price*100}
}
async function loadPeriod(){
 if(!manifest)return;
 let from=Number(g('date-from').value.replace('-','')),to=Number(g('date-to').value.replace('-',''));
 if(!from||!to||monthIdx(from)>monthIdx(to)||monthIdx(to)-monthIdx(from)>11){g('date-error').textContent='시작·종료월을 선택하세요. 한 번에 최대 12개월입니다.';return}
 g('date-error').textContent='';
 const token=++loadToken;activeFetch?.abort();activeFetch=new AbortController();const signal=activeFetch.signal;
 const selected=manifest.months.filter(m=>m.month>=from&&m.month<=to);
 let loaded=[],errors=[];const oldByMonth=groupBy(allRows,d=>d.ym);loading=true;g('export-csv').disabled=true;setLoader('월별 데이터 준비 중...');
 try{
  // Parallel batches; bounded cache avoids retaining many years in memory.
  for(let i=0;i<selected.length;i+=3){
   const batch=selected.slice(i,i+3);
   const result=await Promise.allSettled(batch.map(async m=>{
    const key=m.file+'?v='+m.hash;
    if(cache.has(key))return cache.get(key);
    if(!/^data\/\d{6}\.json$/.test(m.file))throw Error('파일 경로 오류');
    const j=await getJSON(key,AbortSignal.any([signal,AbortSignal.timeout(45000)]));
    if(j.schema!==2||j.month!==m.month||!Array.isArray(j.rows)||j.rows.length!==m.count)throw Error('월 데이터 검증 실패');
    const rows=j.rows.map((r,i)=>decode(r,j.source,j.firstSeen?.[i]??null)).filter(Boolean);
    if(rows.length!==m.count)throw Error('데이터 행 검증 실패');
    cache.set(key,rows);while(cache.size>5)cache.delete(cache.keys().next().value);
    return rows
   }));
   if(token!==loadToken)return;
   result.forEach((v,i)=>{if(v.status==='fulfilled')v.value.forEach(row=>loaded.push(row));else {errors.push(batch[i].month);(oldByMonth.get(batch[i].month)||[]).forEach(row=>loaded.push(row))}});
   setLoader('월별 데이터 로드 '+Math.min(i+3,selected.length)+' / '+selected.length)
  }
  if(token!==loadToken)return;
  allRows=loaded;scopeLoadFailed=errors.length>0;loading=false;g('export-csv').disabled=false;hideLoader();
  const gaps=monthIdx(to)-monthIdx(from)+1-selected.length;
  const legacy=selected.filter(m=>m.source==='legacy').length;
  updateLiveStatus([errors.length?'자료 불러오기 실패 (기존 자료 유지) '+errors.join(', '):'',gaps?'미수집 '+gaps+'개월':'',legacy?'과거 자료 '+legacy+'개월 (해제 미확인)':''].filter(Boolean).join(' · '));
  g('total-count').textContent=allRows.length.toLocaleString();
  syncRegions();applyFilter();updateStickyOffsets();
 }catch(e){if(token===loadToken){loading=false;scopeLoadFailed=true;hideLoader();setStatus('로드 실패: '+e.message,true)}}
}
function opts(el,list,label){const prev=el.value;el.replaceChildren(new Option(label,'all'),...list.map(x=>new Option(x,x)));el.value=list.includes(prev)?prev:'all';}
function syncRegions(){
 opts(g('sido-select'),[...new Set(allRows.map(d=>d.sido))].sort(),'전체 시/도');syncGu()
}
function syncGu(){const s=g('sido-select').value,el=g('gu-select');opts(el,[...new Set(allRows.filter(d=>d.sido===s).map(d=>d.sg))].sort(),'전체 시/군/구');el.disabled=s==='all';syncDong()}
function syncDong(){const s=g('sido-select').value,q=g('gu-select').value,el=g('dong-select');opts(el,[...new Set(allRows.filter(d=>d.sido===s&&d.sg===q).map(d=>d.dong))].sort(),'전체 동');el.disabled=q==='all'}
function stats(rows){
 const prices=rows.map(d=>d.price);
 g('stat-avg').textContent=money(prices.length?prices.reduce((a,b)=>a+b,0)/prices.length:NaN);
 g('stat-med').textContent=money(median(prices));g('stat-max').textContent=money(prices.length?prices.reduce((a,b)=>Math.max(a,b),0):NaN)
}
function momentum(rows){
 // Compare like-size units against strictly earlier contract days. Same-day trades are evaluated together.
 const groups=new Map(),out=[];
 for(const d of rows){if(d.cancel===true||d.kind.includes('직거래'))continue; const k=unit(d);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(d)}
 for(const list of groups.values()){
  list.sort((a,b)=>dateNum(a)-dateNum(b));let prior=0;
  for(let i=0;i<list.length;){
   const day=dateNum(list[i]);let j=i,max=prior;
   for(;j<list.length&&dateNum(list[j])===day;j++){const d=list[j];if(prior>0){const change=(d.price/prior-1)*100;out.push({...d,prior,change})}max=Math.max(max,d.price)}
   prior=max;i=j
  }
 }
 return out
}
function applyFilter(){
 if(loading)return;
 const s=g('sido-select').value,q=g('gu-select').value,dong=g('dong-select').value,search=g('search-input').value.trim().toLowerCase(),area=g('area-select').value;
 scopeRows=allRows.filter(d=>(s==='all'||d.sido===s)&&(q==='all'||d.sg===q)&&(dong==='all'||d.dong===dong)&&(!search||d.apt.toLowerCase().includes(search))&&(area==='all'||(area==='small'?d.area<60:area==='mid'?d.area>=60&&d.area<=85:d.area>85)));
 const active=scopeRows.filter(d=>d.cancel!==true),cancel=scopeRows.filter(d=>d.cancel===true),unknown=scopeRows.filter(d=>d.cancel===null).length;
 const changes=momentum(active),high=changes.filter(d=>d.change>0),drop=changes.filter(d=>d.change<=-5);
 stats(active);g('market-insights').innerHTML=[['해제 거래 제외',active.length.toLocaleString()+'건'],['새로 확인된 거래',active.filter(d=>d.firstSeen).length.toLocaleString()+'건'],['기간 내 최고가 경신',high.length.toLocaleString()+'건'],['이전 최고가 대비 5% 이상 하락',drop.length.toLocaleString()+'건'],['확인된 계약 해제',cancel.length.toLocaleString()+'건']].map(([a,b])=>'<div class="insight-cell"><small>'+a+'</small><strong>'+b+'</strong></div>').join('')+'<div class="insight-note">선택 계약기간·지역 기준. 최고 경신은 같은 지역·단지명·전용면적의 이전 계약일 가격 비교(직거래 제외)이며 역대 신고가가 아닙니다. 새로 확인은 최초 수집 이후 RealDash가 추가 확인한 날짜(신고일 아님). 해제 미확인 '+unknown.toLocaleString()+'건은 기존 자료로 함께 집계됩니다.</div>';
 const panel=g('analysis-panel');panel.hidden=true;g('card-grid').hidden=false;
 if(mode==='latest')filteredRows=active.sort(daySort);
 else if(mode==='new_seen')filteredRows=active.filter(d=>d.firstSeen).sort((a,b)=>b.firstSeen-a.firstSeen||daySort(a,b));
 else if(mode==='top_price')filteredRows=active.sort((a,b)=>b.price-a.price||daySort(a,b));
 else if(mode==='gap_invest')filteredRows=active.filter(d=>d.jPrice>0).sort((a,b)=>b.jRatio-a.jRatio);
 else if(mode==='high')filteredRows=high.sort(daySort);
 else if(mode==='drop')filteredRows=drop.sort((a,b)=>a.change-b.change);
 else if(mode==='cancel')filteredRows=cancel.sort(daySort);
 else if(mode==='volume'){const groups=new Map();for(const d of active){const k=compound(d),a=groups.get(k)||{...d,count:0,maxP:0,minP:Infinity};a.count++;a.maxP=Math.max(a.maxP,d.price);a.minP=Math.min(a.minP,d.price);groups.set(k,a)}filteredRows=[...groups.values()].sort((a,b)=>b.count-a.count)}
 else {
  filteredRows=[];panel.hidden=false;g('card-grid').hidden=true;
  if(mode==='trend')renderTrend(active);
  if(mode==='region')renderRegion(active);
  if(mode==='watch')renderWatch(active)
 }
 renderedCount=0;g('card-grid').replaceChildren();renderPage()
}
function titleLabel(d){return esc(d.sg)+' '+esc(d.dong)}
function card(d,i){
 const vol=mode==='volume',gap=mode==='gap_invest',chg=mode==='high'||mode==='drop';
 const html='<article class="card '+(vol?'card-rank '+(i<3?'top':''):'')+'" tabindex="0" role="button" data-row="'+i+'" aria-label="'+esc(d.apt)+' 거래 이력">'+
 '<div class="badge-row">'+(vol?'<span class="rank-label">'+(i+1)+'위</span><span class="vol-badge">'+d.count+'건</span>':'<span class="badge badge-region">'+titleLabel(d)+'</span>')+(d.cancel===true?'<span class="cancel-tag">계약 해제</span>':'')+(chg?'<span class="'+(d.change>0?'rd-high':'rd-drop')+'">'+(d.change>0?'+':'')+d.change.toFixed(1)+'%</span>':'')+'</div>'+
 '<div class="card-name">'+esc(d.apt)+'</div><div class="card-meta">'+(vol?titleLabel(d):d.area+'㎡ · '+d.pyung+'평 · '+d.floor+'층')+'</div>'+
 (vol?'':'<div class="card-date-row">📅 '+dateText(d)+(d.firstSeen?' · 확인 '+docDate(d.firstSeen):'')+(d.kind?' · '+esc(d.kind):'')+'</div>')+
 (gap?'<div class="gap-grid"><div class="gap-cell"><div class="gap-cell-label">매매가</div><div class="gap-cell-value">'+money(d.price)+'</div></div><div class="gap-div"></div><div class="gap-cell"><div class="gap-cell-label">평균 전세가</div><div class="gap-cell-value">'+money(d.jPrice)+'</div></div><div class="gap-div"></div><div class="gap-cell"><div class="gap-cell-label">GAP</div><div class="gap-cell-value accent">'+money(d.gap)+'</div></div></div><div class="card-meta">전세가율 '+d.jRatio.toFixed(1)+'% · '+(d.rentCount?d.rentCount+'건 표본':'기존 표본 미확인')+'</div>':
 '<div class="card-bottom"><div>'+(vol?'<div class="price-sub">최고 '+money(d.maxP)+'</div><div class="price-sub">최저 '+money(d.minP)+'</div>':'<div class="price-main">'+money(d.price)+'</div><div class="price-sub">'+(chg?'이전 최고 '+money(d.prior):'평당 '+d.pyungPrice.toLocaleString()+'만')+'</div>')+'</div><button class="loan-btn" data-loan="'+i+'">💰 대출 계산</button></div>')+'</article>';
 return html
}
function renderPage(){
 const grid=g('card-grid'),btn=g('more-btn');if(grid.hidden){btn.hidden=true;return}
 if(!filteredRows.length){grid.innerHTML='<div class="empty-state"><div class="empty-icon">🔍</div><p class="empty-msg">'+(mode==='new_seen'?'아직 추가로 확인된 거래가 없습니다. 첫 수집은 비교 기준으로 저장됩니다.':'조건에 맞는 거래가 없습니다.')+'</p></div>';btn.hidden=true;return}
 const items=filteredRows.slice(renderedCount,renderedCount+30);
 grid.insertAdjacentHTML('beforeend',items.map((d,i)=>card(d,renderedCount+i)).join(''));renderedCount+=items.length;
 btn.hidden=renderedCount>=filteredRows.length
}
function groupBy(rows,key){const m=new Map();for(const d of rows){const k=key(d);if(!m.has(k))m.set(k,[]);m.get(k).push(d)}return m}
function table(head,body){return '<table class="rd-table"><thead><tr>'+head.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody></table>'}
function bar(val,max){return '<div class="rd-bar"><i style="width:'+Math.max(0,Math.min(100,max?val/max*100:0)).toFixed(1)+'%"></i></div>'}
function renderTrend(rows){
 const m=[...groupBy(rows,d=>d.ym)].sort((a,b)=>a[0]-b[0]),max=Math.max(1,...m.map(x=>x[1].length));
 let prev=null;const body=m.map(([ym,a])=>{const med=median(a.map(d=>d.price)),delta=prev>0?((med/prev-1)*100).toFixed(1)+'%':'—';prev=med;return '<tr><td>'+ymText(ym)+'</td><td>'+a.length.toLocaleString()+'</td><td>'+bar(a.length,max)+'</td><td>'+money(med)+'</td><td>'+delta+'</td></tr>'}).join('');
 g('analysis-panel').innerHTML='<h2>월별 시장 동향</h2><p>해제 거래 제외 기준. 표본 구성 변화로 중위가는 가격지수와 다릅니다. 수집되지 않은 월은 표시하지 않습니다.</p>'+table(['계약월','거래량','거래량 비교','중위가','직전 표시월 대비'],body)
}
function renderRegion(rows){
 const key=g('sido-select').value==='all'?d=>d.sido:g('gu-select').value==='all'?d=>d.sg:d=>d.dong;
 const m=[...groupBy(rows,key)].sort((a,b)=>b[1].length-a[1].length),max=Math.max(1,...m.map(x=>x[1].length));
 const body=m.map(([name,a])=>'<tr><td>'+esc(name)+'</td><td>'+a.length.toLocaleString()+'</td><td>'+bar(a.length,max)+'</td><td>'+money(median(a.map(d=>d.price)))+'</td><td>'+amt(median(a.map(d=>d.pyungPrice)))+'</td></tr>').join('');
 g('analysis-panel').innerHTML='<h2>지역별 거래 히트맵</h2><p>지역 필터를 세분화하면 시·군·구 또는 동별로 비교합니다. 막대는 선택 범위 거래량의 상대 크기입니다.</p>'+table(['지역','거래량','거래량 강도','중위가','평당 중위가'],body)
}
function renderWatch(rows){
 const win=watch.slice(0,4),group=groupBy(rows,compound),months=[...new Set(rows.map(d=>d.ym))].sort((a,b)=>a-b);
 let html='<h2>관심 단지 · 최대 4개 비교</h2><p>거래 카드의 이력 창에서 관심 단지를 저장하세요. 첫 4개를 비교하며 필터·기간 내 해제 거래 제외만 표시합니다.</p>';
 if(!watch.length)html+='<div class="rd-empty">저장한 단지가 없습니다.</div>';
 else{
  html+='<div class="rd-history-tools">'+watch.map((k,i)=>'<button class="rd-btn" data-remove="'+i+'">'+esc(k.split('|').at(-1))+' ×</button>').join('')+'</div>';
  const body=months.map(ym=>'<tr><td>'+ymText(ym)+'</td>'+win.map(k=>{const a=(group.get(k)||[]).filter(d=>d.ym===ym);return '<td>'+money(median(a.map(d=>d.price)))+' <small>('+a.length+')</small></td>'}).join('')+'</tr>').join('');
  html+=table(['계약월',...win.map(k=>k.split('|').at(-1))],body)
 }
 g('analysis-panel').innerHTML=html
}
function openModal(id){g(id).classList.add('open');g(id).setAttribute('aria-hidden','false');document.body.style.overflow='hidden';g(id).querySelector('button')?.focus()}
function closeModal(id){g(id).classList.remove('open');g(id).setAttribute('aria-hidden','true');document.body.style.overflow=''}
window.closeModal=closeModal;
function history(d){
 historyKey=compound(d);let group=allRows.filter(a=>compound(a)===historyKey).sort(daySort);
 g('history-apt-name').textContent=d.apt;g('history-region').textContent=d.sido+' '+d.sg+' '+d.dong+' · 선택 기간 거래';
 const areas=[...new Set(group.map(a=>a.area))].sort((a,b)=>a-b);
 g('history-list').innerHTML='<div class="rd-history-tools"><button id="watch-toggle" class="rd-btn primary">'+(watch.includes(historyKey)?'★ 관심 해제':'☆ 관심 등록')+'</button><select class="form-select" id="history-area" aria-label="전용면적"><option value="all">모든 면적</option>'+areas.map(a=>'<option value="'+a+'">'+a+'㎡</option>').join('')+'</select></div><div id="history-content"></div>';
 const render=()=>{const sel=g('history-area').value,list=group.filter(a=>sel==='all'||a.area===Number(sel)),valid=list.filter(a=>a.cancel!==true),month=[...groupBy(valid,a=>a.ym)].sort((a,b)=>a[0]-b[0]),max=month.reduce((m,[k,v])=>Math.max(m,median(v.map(a=>a.price))),1);g('history-content').innerHTML='<small>월별 중위가 · '+valid.length+'건 (면적 구성에 유의)</small><div class="rd-chart">'+month.map(([ym,a])=>{const med=median(a.map(t=>t.price));return '<div class="rd-chart-row"><span>'+ymText(ym)+'</span>'+bar(med,max)+'<strong>'+money(med)+'</strong></div>'}).join('')+'</div>'+list.slice(0,500).map(a=>'<div class="history-item"><div class="history-date-full">'+dateText(a)+(a.cancel?'<div class="cancel-tag">해제</div>':'')+'</div><span class="history-area">'+a.area+'㎡</span><span class="history-floor">'+a.floor+'층</span><div style="text-align:right"><div class="history-price">'+money(a.price)+'</div><div class="history-pyung">평당 '+a.pyungPrice.toLocaleString()+'만</div></div></div>').join('')+(list.length>500?'<p>최근 500건 표시</p>':'')};
 const insight=document.createElement('a');insight.className='rd-btn primary';insight.textContent='단지 정밀 분석';insight.href='js/apt.html?'+new URLSearchParams({sido:d.sido,gu:d.sg,dong:d.dong,name:d.apt,address:d.jibun||'',area:d.area}).toString();g('history-area').parentElement.append(insight);
 g('history-area').addEventListener('change',render);g('watch-toggle').onclick=()=>{if(watch.includes(historyKey))watch=watch.filter(k=>k!==historyKey);else if(watch.length<30)watch.push(historyKey);else{alert('최대 30개까지 저장할 수 있습니다.');return}saveWatch();g('watch-toggle').textContent=watch.includes(historyKey)?'★ 관심 해제':'☆ 관심 등록';if(mode==='watch')applyFilter()};
 render();openModal('history-modal')
}
function openCalc(d){
 g('modal-apt-name').textContent=d.apt;g('modal-reg-badge').textContent='수동 가정';g('modal-reg-badge').className='reg-badge-modal free';g('calc-price').value=mode==='volume'?d.maxP:d.price;switchTab('loan');openModal('dsr-modal');recalc()
}
function val(id,max=Infinity){return Math.min(max,Math.max(0,Number(g(id).value)||0))}
function recomputeLoan(p,income,base,stress,ltv,dsr,years,debt,cap){const n=Math.max(1,years)*12,r=(base+stress)/1200;const factor=r===0?1/n:r/(1-Math.pow(1+r,-n));return Math.max(0,Math.min(p*ltv/100,Math.max(0,income*dsr/100-debt)/(factor*12),cap||Infinity))}
function recalc(){
 const p=val('calc-price'),income=val('calc-income'),base=val('calc-base-rate',100),stress=val('calc-stress',100),years=Math.max(1,val('calc-years',50));
 const loan=recomputeLoan(p,income,base,stress,val('calc-ltv',100),val('calc-dsr',100),years,val('calc-debt'),val('calc-cap'));
 const r=base/1200,n=years*12,pay=r===0?loan/n:loan*r/(1-Math.pow(1+r,-n));
 g('calc-result').textContent=amt(loan);g('calc-cash').textContent='필요 자본금 '+amt(p-loan);g('calc-payment').textContent='기본금리 기준 월 상환액 '+amt(pay);
 const rate=val('calc-tax-rate',100),tax=p*rate/100,edu=p*val('calc-edu-rate',100)/100,special=p*val('calc-special-rate',100)/100,disc=Math.min(tax,val('calc-discount'));
 for(const [id,x] of Object.entries({'tax-acquisition':tax,'tax-edu':edu,'tax-special':special,'tax-discount':-disc,'tax-total':tax+edu+special-disc}))g(id).textContent=amt(x);
 g('tax-rate-note').textContent='입력 세율 '+rate+'%';
 const fRate=val('calc-fee-rate',100),fee=Math.min(p*fRate/100,val('calc-fee-cap')||Infinity),vat=fee*val('calc-vat',100)/100;
 g('fee-rate').textContent=fRate+'%';g('fee-amount').textContent=amt(fee);g('fee-vat').textContent=amt(vat);g('fee-total').textContent=amt(fee+vat)
}
function switchTab(t){document.querySelectorAll('.modal-tab').forEach(b=>b.classList.toggle('active',b.dataset.tab===t));document.querySelectorAll('.modal-panel').forEach(p=>p.classList.toggle('hidden',p.id!=='panel-'+t));recalc()}
function csvCell(v){let s=String(v??'');if(/^[=+@\-\t\r]/.test(s)&&typeof v!=='number')s="'"+s;return '"'+s.replaceAll('"','""')+'"'}
function exportCSV(){
 const rows=scopeRows;const fields=['시도','시군구','동','아파트','면적㎡','층','계약일','매매가(만원)','전세평균(만원)','해제','거래유형','자료','RealDash 최초확인일'];
 const csv=[fields,...rows.map(d=>[d.sido,d.sg,d.dong,d.apt,d.area,d.floor,dateText(d),d.price,d.jPrice||'',d.cancel===null?'미확인':d.cancel?'해제':'미해제',d.kind,d.source,d.firstSeen?docDate(d.firstSeen):''])].map(a=>a.map(csvCell).join(',')).join('\r\n');
 const url=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'})),link=document.createElement('a');link.href=url;link.download='RealDash_'+g('date-from').value+'_'+g('date-to').value+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
document.addEventListener('DOMContentLoaded',()=>{
 const theme=g('theme-toggle');theme.textContent=document.documentElement.dataset.theme==='dark'?'☀️':'🌙';theme.onclick=()=>{let t=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=t;theme.textContent=t==='dark'?'☀️':'🌙';try{localStorage.setItem('theme',t)}catch{}};
 g('sido-select').onchange=()=>{syncGu();applyFilter()};g('gu-select').onchange=()=>{syncDong();applyFilter()};g('dong-select').onchange=applyFilter;g('area-select').onchange=applyFilter;
 let timer;g('search-input').oninput=()=>{clearTimeout(timer);timer=setTimeout(applyFilter,180)};
 g('date-from').onchange=()=>{followLatest=false;loadPeriod()};g('date-to').onchange=()=>{followLatest=false;loadPeriod()};g('reset-date').onclick=()=>{followLatest=true;chooseDefaults();loadPeriod()};g('refresh-data').onclick=()=>refreshManifest(true);g('export-csv').onclick=exportCSV;
 document.querySelectorAll('.tab-btn').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;document.querySelectorAll('.tab-btn').forEach(x=>x.classList.toggle('active',x===b));applyFilter()});
 g('more-btn').onclick=renderPage;if('IntersectionObserver'in window){new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)&&!g('more-btn').hidden&&!loading)renderPage()},{rootMargin:'150px'}).observe(g('more-btn'))}g('manual-calc').onclick=()=>openCalc({apt:'직접 입력',price:0,maxP:0});g('card-grid').addEventListener('click',e=>{const loan=e.target.closest('[data-loan]'),card=e.target.closest('[data-row]');if(loan)openCalc(filteredRows[Number(loan.dataset.loan)]);else if(card)history(filteredRows[Number(card.dataset.row)])});
 g('card-grid').addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches('[data-row]')){e.preventDefault();history(filteredRows[Number(e.target.dataset.row)])}});
 g('analysis-panel').addEventListener('click',e=>{const b=e.target.closest('[data-remove]');if(b){watch=watch.filter((_,i)=>i!==Number(b.dataset.remove));saveWatch();applyFilter()}});
 document.querySelectorAll('.modal-tab').forEach(b=>b.onclick=()=>switchTab(b.dataset.tab));
 document.querySelectorAll('#dsr-modal input,#dsr-modal select').forEach(b=>b.addEventListener('input',recalc));
 
 for(const id of ['history-modal','dsr-modal']){g(id).setAttribute('aria-hidden','true');g(id).addEventListener('click',e=>{if(e.target===g(id))closeModal(id)})}
 document.addEventListener('keydown',e=>{if(e.key==='Escape'){for(const id of ['history-modal','dsr-modal'])if(g(id).classList.contains('open'))closeModal(id)}});
 window.addEventListener('resize',updateStickyOffsets,{passive:true});if('ResizeObserver'in window)new ResizeObserver(updateStickyOffsets).observe(document.querySelector('.app-header'));
 updateStickyOffsets();init();setInterval(()=>refreshManifest(),120000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshManifest()})
});
