'use strict';
const S=LandSignal,$=id=>document.getElementById(id),fmt=n=>n==null?'—':n.toLocaleString('ko-KR'),money=n=>n==null?'—':(n/10000).toFixed(2)+'억',pct=n=>n==null?'비교 제한':(n>0?'+':'')+n.toFixed(1)+'%';
let regionView='list';try{if(localStorage.getItem('realdash.signal.regionView')==='grid')regionView='grid'}catch{}
let manifest=null,loaded=new Map(),checks=new Map(),result=null,watch=[],busy=false,polling=false;
try{watch=JSON.parse(localStorage.getItem('realdash.watch.v2')||'[]');if(!Array.isArray(watch))watch=[]}catch{watch=[]}
const el=(tag,text,cls)=>{const x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;return x};
function cell(tr,t,cls){tr.append(el('td',t,cls))}
function status(t,cls='neutral'){$('status').textContent=t;$('status').className='pill '+cls}
function lock(v){busy=v;for(const b of $('health-table').querySelectorAll('button[data-file]'))b.disabled=v;for(const id of ['run','refresh','check-all','repair','copy','share','print','csv'])$(id).disabled=v||(['copy','share','print','csv'].includes(id)&&!result)}
function metric(parent,label,value,note='',cls=''){const x=el('div',null,'metric');x.append(el('small',label),el('strong',value,cls),el('span',note));parent.append(x)}
function setOptions(target,values,title){const v=target.value;target.replaceChildren(new Option(title,''),...values.map(s=>new Option(s,s)));if(values.includes(v))target.value=v}
function cleanParam(s){return typeof s==='string'?s.slice(0,80):''}
function syncGu(){const v=$('sido').value;const rows=[...loaded.values()].flatMap(a=>a.rows);setOptions($('gu'),[...new Set(rows.filter(r=>!v||r[0]===v).map(r=>r[1]))].sort(),'전체')}
function isGuard(){return document.documentElement.dataset.view==='guard'}
function health(){
 const now=Date.now(),current=S.ym(S.todayKST(now)),entries=new Map(manifest.months.map(m=>[m.month,m]));
 const range=S.months(202504,current),latest=entries.get(current),counts={ok:0,warn:0,error:0},issues=S.guardConsistency(manifest),freshness=S.monthFreshness(latest,now,current),refresh=freshness.filter(x=>x.state!=='fresh');
 $('health-table').replaceChildren();
 for(const m of [...range].reverse()){const o=entries.get(m),h=S.monthHealth(o,now,current),c=o?.coverage,ck=checks.get(m);if(ck?.state==='error'){h.state='error';h.reasons.push(ck.note)}
 const tr=el('tr'),progress=o?.recoveryProgress;if(o?.integrity?.state==='pending'&&h.state==='ok'){h.state='warn';h.reasons.push('API 응답·저장 건수 대조 필요')}counts[h.state]++;cell(tr,S.monthLabel(m));cell(tr,fmt(o?.count));cell(tr,c?(c.fresh??c.available)+'/'+c.expected:progress?'복구 '+progress.fresh+'/'+progress.expected:'전국 미확인');cell(tr,c?(c.rentFresh??c.rentAvailable)+'/'+c.expected:progress?'복구 '+progress.rentFresh+'/'+progress.expected:'전국 미확인');if(c){tr.children[2].title='보유 '+c.available+' / '+c.expected+(c.pendingTrade?.length?' · 복구 대상 '+c.pendingTrade.join(', '):'');tr.children[3].title='보유 '+c.rentAvailable+' / '+c.expected+(c.pendingRent?.length?' · 복구 대상 '+c.pendingRent.join(', '):'')}cell(tr,o?.source==='legacy'&&h.state!=='error'?(progress?(o.smartValidation?.state==='held'?'독립 검증 보류 · 기존 자료':progress.fresh===progress.expected&&progress.rentFresh===progress.expected?'검증/공개 대기':'복구 중 · 기존 자료'):'과거 전국 수집 대기'):({ok:'수집·검증 완료',warn:'추가 확인',error:'오류'})[h.state],h.state==='ok'?'good':h.state);tr.lastChild.title=[...h.reasons,...h.freshness.map(x=>x.reason)].join(' · ')+(o?.smartValidation?' · 독립 검증 '+o.smartValidation.verifiedDistricts+'/'+o.smartValidation.requiredDistricts+' · '+o.smartValidation.reason:'');
 const td=el('td');const b=el('button',ck?ck.note:'검사');if(o)b.dataset.file='true';b.disabled=!o||busy;b.title=ck?.detail||h.reasons.join(' · ');b.addEventListener('click',()=>verifyOne(m));td.append(b);tr.append(td);$('health-table').append(tr)}
 const p=$('health-kpis');p.replaceChildren();metric(p,'수집·검증 완료 월',fmt(counts.ok),'매매·전세 원본 대조 포함','good');metric(p,'추가 확인 필요 월',fmt(counts.warn),'누락 또는 검증 대기','warn');metric(p,'파일 오류·누락 월',fmt(counts.error),'전체 조회 기간','error');metric(p,'이번 달 자료 갱신',!freshness.length?'자료 없음':refresh.length?'갱신 확인':'정상',freshness.length?freshness.map(x=>x.reason).join(' · '):'최신월 없음',refresh.length||!freshness.length?'warn':'good');
 const timeText=t=>Number.isFinite(Date.parse(t))?new Date(t).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}):'미확인';
 const freshnessText=freshness.map(x=>x.label+' 최근 성공 '+timeText(x.time)+' / 가장 오래된 지역 '+timeText(x.oldest)+' ('+(x.known==null?'전국 시각 미확인':x.known+'개 지역')+')');

 const a=manifest.collection,recovery=a?.recovery,extra=range.filter(m=>!entries.has(m)),sum=manifest.months.reduce((n,m)=>n+m.count,0);
 $('health-note').textContent=[a?'최근 실행 기록: '+(a.state==='ok'?'성공':a.state==='failed'?'실패':'부분 성공/미확인'): '최근 수집 기록 없음',extra.length?'누락 계약월 '+extra.map(S.monthLabel).join(', '):'월 파일 목록 연속',sum!==manifest.total?'공개 목록 거래 건수 불일치':'전체 공개 거래 기록 '+fmt(sum)+'건', recovery?'최근 실행 당시 자동 복구 잔여 매매 '+fmt(recovery.pendingTrade)+' / 전세 '+fmt(recovery.pendingRent)+' 지역별 월 수집 건':null,recovery?.months?.some(m=>m.awaitingPublication)?'수집 완료 후 검증/공개 대기 '+recovery.months.filter(m=>m.awaitingPublication).length+'개월':null,...freshnessText,...issues,refresh.length?'갱신 경고는 수집·검증 완료 월 집계에 포함하지 않습니다.':null,'수집 완료 지역 기준입니다. 아직 신고되지 않은 개별 거래는 포함되지 않을 수 있습니다.'].filter(Boolean).join(' · ');
 renderValidation();renderIntegrity();
 const actual=manifest.months.filter(m=>m.coverage?.expected&&m.source==='molit'),target=manifest.integrity?.expected;
 const own=k=>actual.reduce((sum,m)=>sum+(m.coverage[k]||0),0);
 if(Number.isInteger(target)&&target>0){const panel=$('health-note');panel.textContent+=' · 보유 매매 '+fmt(own('available'))+'/'+fmt(target)+' · 보유 전세 '+fmt(own('rentAvailable'))+'/'+fmt(target)+' (기존 보존 포함, 최신 확인율과 구분)';}
 const invalid=counts.error||sum!==manifest.total||issues.length,unresolved=counts.warn;
 status(invalid?'데이터 정합성 확인 필요':unresolved?'누락·검증 대기 확인 필요':refresh.length?'전체 수집·검증 완료 · 최신 갱신 권장':'전체 수집·검증 완료',invalid?'error':unresolved||refresh.length?'warn':'good');
}
function renderValidation(){
 const panel=$('validation-panel');panel.replaceChildren();
 const checked=manifest.months.filter(m=>m.smartValidation);
 panel.hidden=!checked.length;
 if(!checked.length)return;
 const detail=el('details');detail.append(el('summary','SMART VALIDATION · 시·도별 데이터 비교 ('+checked.length+'개월)'));
 for(const m of [...checked].reverse()){
  const v=m.smartValidation,wrap=el('div',null,'validation-month');
  const held=m.source==='legacy',heading=el('div',null,'validation-heading');
  heading.append(el('b',S.monthLabel(m.month)),el('span',held?'기존 자료 유지':'검증 완료 · 공개',held?'pill warn':'pill good'));
  wrap.append(heading,el('p','의심 지역 독립 재조회 '+fmt(v.verifiedDistricts)+' / '+fmt(v.requiredDistricts)+'개'+(v.extremeProvinces?.length?' · 큰 감소: '+v.extremeProvinces.join(', '):''),'muted'));
  if(v.comparison?.length){
   const sc=el('div',null,'scroll'),table=el('table'),head=el('thead'),tr=el('tr');
   for(const label of ['시·도','기존 기록','신규 API','차이']){const th=el('th',label);th.scope='col';tr.append(th)}
   head.append(tr);const body=el('tbody');
   for(const x of v.comparison.filter(x=>x.legacy)){const row=el('tr');cell(row,x.province);cell(row,fmt(x.legacy));cell(row,fmt(x.candidate));cell(row,(x.delta>0?'+':'')+fmt(x.delta),x.suspicious?'warn':'');body.append(row)}
   table.append(head,body);sc.append(table);wrap.append(sc);
  }
  if(v.zeroRegionWarnings?.length)wrap.append(el('p','당시 SMART VALIDATION 0건 경고: '+v.zeroRegionWarnings.join(', ')+' · 현재 상태는 위 DATA INTEGRITY에서 확인','note'));
  detail.append(wrap);
 }
 panel.append(detail);
}
function renderIntegrity(){
 const host=$('integrity-panel');host.replaceChildren();
 const a=manifest.integrity;
 host.append(el('h3','DATA INTEGRITY · API 원본 검증'));
 if(!a?.expected){host.append(el('p','아직 API 원본 검증 기록이 없습니다. GitHub Actions에서 repair를 실행해 주세요.','note'));return}
 const issues=S.guardConsistency(manifest);const box=el('div',null,'metrics');const percent=n=>issues.length||!Number.isInteger(n)||n<0||n>a.expected?'확인 필요':n===a.expected?'100%':(Math.floor(n/a.expected*10000)/100).toFixed(2)+'%';
 metric(box,'매매 검증률',percent(a.tradeVerified),fmt(a.tradeVerified)+' / '+fmt(a.expected)+' 지역·월',!issues.length&&a.tradeVerified===a.expected?'good':'warn');
 metric(box,'전세 검증률',percent(a.rentVerified),fmt(a.rentVerified)+' / '+fmt(a.expected)+' 지역·월',!issues.length&&a.rentVerified===a.expected?'good':'warn');
 if(issues.length)host.append(el('p',issues.join(' · ')+' — 배포된 월별 파일과 집계를 먼저 확인하세요.','note'));
 host.append(box,el('p','수집률과 별도로 API 응답 건수, 지역·계약월, 저장 건수·해시와 전세 연결값을 확인합니다. 시·도 전체 0건은 반복 응답이 같아도 확인 대기로 유지합니다. 광주·전남은 통합특별시 신설 코드로 조회하고 기간 비교를 위해 기존 지역명으로 구분합니다.','muted'));
 host.append(el('p','확인된 전세 API 계약 '+fmt(a.jeonseContracts)+'건 · 지번 정보가 없어 매매 연결에서 제외된 계약 '+fmt(a.unmatchedAddress)+'건. 전세 자료는 개별 계약 목록이 아닌 단지·면적별 집계로 제공됩니다.','note'));
 const dt=el('details');dt.open=a.state!=='verified';dt.append(el('summary','월별 검증 및 이상 지역'));
 const scroll=el('div',null,'scroll'),table=el('table'),head=el('thead'),tr=el('tr');
 for(const label of ['계약월','매매 검증','전세 검증','확인 필요 시·도 / 상태']){const th=el('th',label);th.scope='col';tr.append(th)}head.append(tr);const body=el('tbody');
 for(const m of [...manifest.months].reverse()){
  const i=m.integrity,st=m.integrityStaged;if(!i)continue;
  const row=el('tr');cell(row,S.monthLabel(m.month));cell(row,fmt(i.tradeVerified)+' / '+fmt(i.expected));cell(row,fmt(i.rentVerified)+' / '+fmt(i.expected));
  const anomalies=[...(i.zeroTradeProvinces||[]).map(x=>'매매 0건: '+x),...(i.zeroRentProvinces||[]).map(x=>'전세 0건: '+x)];
  if(st){anomalies.push('비공개 복구 검증 '+st.tradeVerified+'/'+st.expected+' · '+st.rentVerified+'/'+st.expected);if(st.zeroTradeProvinces?.length)anomalies.push('복구 매매 0건: '+st.zeroTradeProvinces.join(', '));if(st.zeroRentProvinces?.length)anomalies.push('복구 전세 0건: '+st.zeroRentProvinces.join(', '))}
  const consistent=i.state==='verified'&&i.tradeVerified===i.expected&&i.rentVerified===i.expected&&!anomalies.length;
  cell(row,anomalies.join(' · ')||(consistent?'원본 대조 완료':'재수집·대조 대기'),consistent?'good':'warn');body.append(row)
 }
 table.append(head,body);scroll.append(table);dt.append(scroll);host.append(dt);
}
async function request(url){const r=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(60000)});if(!r.ok)throw Error('HTTP '+r.status);return r}
async function load(m,force=false){
 const x=manifest.months.find(v=>v.month===m);if(!x){checks.set(m,{state:'error',note:'파일 없음'});throw Error('월 없음')}
 if(!force&&loaded.has(m))return loaded.get(m);
 try{const url='../'+x.file+'?v='+encodeURIComponent(x.hash||Date.now());const bytes=await(await request(url)).arrayBuffer();let hashOK=false;
 if(globalThis.crypto?.subtle&&typeof x.hash==='string'&&/^[a-f0-9]{16}$/i.test(x.hash)){const digest=await crypto.subtle.digest('SHA-256',bytes);const hash=[...new Uint8Array(digest)].map(b=>b.toString(16).padStart(2,'0')).join('');if(!hash.startsWith(x.hash.toLowerCase()))throw Error('해시 불일치');hashOK=true}
 const obj=JSON.parse(new TextDecoder().decode(bytes));S.validateRows(obj,x);const val={rows:obj.rows,meta:x};loaded.set(m,val);checks.set(m,{state:hashOK?'ok':'warn',note:hashOK?'검증 완료':'행 검증 / 해시 미확인'});return val
 }catch(e){loaded.delete(m);checks.set(m,{state:'error',note:'검사 실패',detail:e.message});throw e}
}
async function verifyOne(m){if(busy)return;lock(true);try{await load(m,true)}catch{}finally{lock(false);health()}}
async function validateAll(){if(busy||!manifest)return;lock(true);try{for(const m of manifest.months){status('파일 검사 중 '+S.monthLabel(m.month));try{await load(m.month,true)}catch{}loaded.delete(m.month);health()}}finally{lock(false);health();if(!isGuard())await run()}}
function dateInput(){return +$('end').value.replaceAll('-','')}
function setFilters(params){if(!params)return;const end=cleanParam(params.get('end'));if(/^\d{4}-\d{2}-\d{2}$/.test(end)&&end<=$('end').max&&end>=$('end').min)$('end').value=end;$('apt').value=cleanParam(params.get('apt'));$('watch').checked=false;$('sido').dataset.pending=cleanParam(params.get('sido'));$('gu').dataset.pending=cleanParam(params.get('gu'))}
async function init(first=false){if(busy)return;lock(true);result=null;renderRegions();loaded.clear();checks.clear();try{manifest=S.checkManifest(await(await request('../manifest.json?t='+Date.now())).json());const max=S.todayKST(),latest=manifest.latestDate||max,end=Math.min(S.shift(max,-35),latest);$('end').max=S.dateLabel(max);$('end').min=S.monthLabel(manifest.months[0].month)+'-01';if(first||!$('end').value)$('end').value=S.dateLabel(Math.max(end,+$('end').min.replaceAll('-','')));if(first)setFilters(new URLSearchParams(location.search));health()}catch(e){status('데이터 목록 로드 실패','error');$('health-note').textContent=e.message;manifest=null;$('market-kpis').replaceChildren();$('market-note').textContent='자료를 읽을 수 없습니다.'}finally{lock(false)}if(manifest&&!isGuard())await run()}
async function run(){if(busy||!manifest||isGuard())return;const end=dateInput();if(!Number.isInteger(end)||!$('end').value||!$('end').checkValidity()){ $('filter-note').textContent='유효한 종료일을 선택하세요.';return}
 lock(true);result=null;renderRegions();try{const start=S.shift(end,-6),prevStart=S.shift(end,-13),histStart=S.shift(start,-90),needed=S.months(S.ym(histStart),S.ym(end));
 for(const m of [...loaded.keys()])if(!needed.includes(m))loaded.delete(m);
 const missing=[];for(const m of needed){status('분석자료 확인 '+S.monthLabel(m));try{await load(m)}catch{missing.push(m)}}
 const rows=[...loaded.values()].flatMap(x=>x.rows);
 setOptions($('sido'),[...new Set(rows.map(r=>r[0]))].sort(),'전국');if($('sido').dataset.pending){$('sido').value=$('sido').dataset.pending;if($('sido').selectedIndex<0)$('sido').value='';delete $('sido').dataset.pending}
 syncGu();if($('gu').dataset.pending){$('gu').value=$('gu').dataset.pending;if($('gu').selectedIndex<0)$('gu').value='';delete $('gu').dataset.pending}
 const valid=m=>loaded.has(m)&&S.complete(loaded.get(m).meta);
 const compare=S.months(S.ym(prevStart),S.ym(end)).every(valid),history=needed.every(valid);
 const options={sido:$('sido').value,gu:$('gu').value,apt:$('apt').value.trim(),onlyWatch:$('watch').checked,watch,canCompare:compare,canHistory:history};
 result={...S.analyse(rows,end,options),options,missing};render();
 $('filter-note').textContent='최근 계약은 추가 신고로 집계가 변할 수 있습니다. 기본 종료일은 오늘보다 35일 전(최신 공개 계약일 이내)으로 설정합니다.'+(missing.length?' · 로드 실패/미보유: '+missing.map(S.monthLabel).join(', '):'')+(options.onlyWatch?' · 관심 단지 '+watch.length+'개':'');
 }catch(e){$('market-note').textContent='분석 실패: '+e.message;result=null}finally{lock(false);health()}}
function cards(target,list,allow){target.replaceChildren();if(!allow||!list.length){target.append(el('p',!allow?'90일 기준 비교에 필요한 수집 범위가 확인되지 않았습니다.':'경신 조건을 충족하는 거래가 없습니다.','empty'));return}for(const x of list.slice(0,8)){const r=x.r,d=el('div',null,'event'),l=el('div');l.append(el('b',r[3]),el('small',r[0]+' '+r[1]+' · '+r[4]+'㎡ · '+S.dateLabel(r[6]*100+r[7])));const z=el('div');z.append(el('strong',money(r[8])+' '+pct(x.pct),x.pct>0?'error':'good'),el('small','이전 '+money(x.prior)));d.append(l,z);target.append(d)}}
function scope(){const o=result.options;return [o.sido||'전국',o.gu,o.apt,o.onlyWatch?'관심단지':''].filter(Boolean).join(' / ')}
function reportText(){if(!result)return '';const r=result,a=$('author').value.trim();return [a?'작성: '+a:'RealDash · LAND SIGNAL','주간 실거래 브리핑 | '+scope(),S.dateLabel(r.start)+' ~ '+S.dateLabel(r.end),'직전: '+S.dateLabel(r.prevStart)+' ~ '+S.dateLabel(r.previous),'해제되지 않은 거래 '+fmt(r.count)+'건 / 직전 '+fmt(r.previousCount)+'건 ('+pct(r.change)+')','계약 해제 '+fmt(r.cancelled)+'건 · 해제 여부 미확인 '+fmt(r.unknown)+'건','매매 중위가격 '+money(r.median),'전세가율(연결된 전세 기준) 중위값 '+(r.ratio==null?'—':r.ratio.toFixed(1)+'%')+' (표본 '+r.ratioN+'건)','최근 90일 최고/최저가 경신 '+(r.canHistory?r.highs.length+' / '+r.lows.length:'비교 제한'),'관측 범위: '+S.dateLabel(r.histStart)+' ~ '+S.dateLabel(r.end),r.missing.length?'누락 월: '+r.missing.map(S.monthLabel).join(', '):'','현재 공개된 거래 기준. 계약 취소 건수는 해제 발생일이 아닌 계약일 기준. 투자 예측이 아닙니다.'].filter(Boolean).join('\n')}
function render(){const r=result,p=$('market-kpis');p.replaceChildren();metric(p,'해제되지 않은 거래',fmt(r.count)+'건','직전 '+fmt(r.previousCount)+'건');metric(p,'주간 거래량 변화',pct(r.change),'두 기간에 각각 5건 이상, 수집 완료 기준',r.change==null?'warn':r.change>=0?'good':'error');metric(p,'계약 해제 / 해제 여부 미확인',r.cancelled+' / '+r.unknown,'계약일 기준');metric(p,'매매 중위가',money(r.median),'전세가율(연결된 전세 기준) '+(r.ratio==null?'—':r.ratio.toFixed(1)+'%')+' · 표본 '+r.ratioN+'건');
 $('market-note').textContent=scope()+' · '+S.dateLabel(r.start)+' ~ '+S.dateLabel(r.end)+' · 최고/최저는 90일 전부터 당일 이전까지 동일 단지·면적의 정상 중개 거래 3건 이상 비교(역대 신고가 아님). 최근 월의 신고 시차로 거래 수는 변할 수 있습니다. '+(!r.canCompare?'일부 수집범위 미확인으로 증감률을 숨깁니다. ':'')+(!r.canHistory?'비교 이력 범위 미확인.':'');
 $('high-n').textContent=r.canHistory?r.highs.length+'건':'비교 제한';$('low-n').textContent=r.canHistory?r.lows.length+'건':'비교 제한';cards($('highs'),r.highs,r.canHistory);cards($('lows'),r.lows,r.canHistory);renderRegions();$('report-text').textContent=reportText()}
function regionTone(v){return v==null?'na':v>0?'up':v<0?'down':'flat'}
function regionRows(rows,query,sort){
 const q=query.trim().toLocaleLowerCase('ko-KR');
 const a=rows.filter(x=>!q||x.region.toLocaleLowerCase('ko-KR').includes(q));
 const name=(a,b)=>a.region.localeCompare(b.region,'ko');
 return a.sort((a,b)=>{
  if(sort==='name')return name(a,b);
  if(sort==='increase'||sort==='decrease'){
   if(a.change==null||b.change==null)return (a.change==null)-(b.change==null)||name(a,b);
   return (sort==='increase'?b.change-a.change:a.change-b.change)||name(a,b);
  }
  return b.current-a.current||name(a,b);
 });
}
function renderRegions(){
 const list=$('region-table'),grid=$('region-grid'),empty=$('region-empty');
 const rows=regionRows(result?.regions||[],$('region-search').value,$('region-sort').value);
 $('region-list-btn').setAttribute('aria-pressed',String(regionView==='list'));
 $('region-grid-btn').setAttribute('aria-pressed',String(regionView==='grid'));
 $('region-list').hidden=regionView!=='list';grid.hidden=regionView!=='grid';
 empty.hidden=rows.length>0||!result;
 $('region-count').textContent=result?fmt(rows.length)+'개 지역 · 전체 '+fmt(result.regions.length)+'개':'분석 결과 확인 중';
 list.replaceChildren();grid.replaceChildren();
 for(const x of rows){
  const tone=regionTone(x.change);
  const tr=el('tr');cell(tr,x.region);cell(tr,fmt(x.current)+'건','rg-number');cell(tr,fmt(x.previous)+'건','rg-number');
  const d=el('td');d.append(el('span',pct(x.change),'rg-change rg-'+tone));tr.append(d);list.append(tr);
  const tile=el('article',null,'region-tile rg-'+tone);
  const heading=el('h3',x.region,'region-name');const delta=el('strong',pct(x.change),'region-delta');
  const volume=el('div',null,'region-volume');volume.append(el('strong',fmt(x.current)+'건'),el('small','직전 '+fmt(x.previous)+'건'));
  tile.append(heading,delta,volume);grid.append(tile);
 }
}
function setRegionView(v){regionView=v;try{localStorage.setItem('realdash.signal.regionView',v)}catch{};renderRegions()}
$('region-list-btn').onclick=()=>setRegionView('list');$('region-grid-btn').onclick=()=>setRegionView('grid');
$('region-search').oninput=renderRegions;$('region-sort').onchange=renderRegions;
renderRegions();
async function copy(t,b){try{await navigator.clipboard.writeText(t);const prev=b.textContent;b.textContent='복사 완료';setTimeout(()=>b.textContent=prev,1200)}catch{prompt('아래 내용을 복사하세요.',t)}}
function csv(){if(!result)return;const safe=v=>{let s=String(v??'');if(/^[=+\-@\t\r]/.test(s)&&typeof v!=='number')s="'"+s;return '"'+s.replaceAll('"','""')+'"'};const lines=[['지역','이번 기간','직전 기간','증감률(%)'],...result.regions.map(r=>[r.region,r.current,r.previous,r.change??''])];const b=new Blob(['\ufeff'+lines.map(r=>r.map(safe).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}),u=URL.createObjectURL(b),a=el('a');a.href=u;a.download='LAND_SIGNAL_'+result.end+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
try{document.documentElement.dataset.theme=localStorage.getItem('theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')}catch{}
$('theme').onclick=()=>{const t=document.documentElement.dataset.theme==='light'?'dark':'light';document.documentElement.dataset.theme=t;try{localStorage.setItem('theme',t)}catch{}};
$('repair').onclick=()=>{if(!manifest)return;const current=S.ym(S.todayKST()),map=new Map(manifest.months.map(x=>[x.month,x]));let lines=['RealDash DATA GUARD 복구 안내','GitHub Actions → RealDash — Collect and Deploy → Run workflow','먼저 check-api로 인증 확인. 실제 복구 전 Actions 로그 및 기존 데이터 확인.','누락·원본 대조 대기 지역 복구: operation=repair, 기간 입력 없이 실행하면 2025년 4월부터 전체 미해결 지역 자동 탐색. 한 실행에서 최대 3차까지 실패 서비스만 재요청하고 남은 대상은 다음 실행에서 이어서 복구. 최신월 갱신은 fast 또는 collect.'];for(const m of S.months(202504,current)){const x=map.get(m),h=S.monthHealth(x);if(h.state!=='ok'||checks.get(m)?.state==='error'){lines.push(S.monthLabel(m)+': '+h.reasons.join(', ')+(checks.get(m)?.state==='error'?' · '+(checks.get(m).detail||'파일 검사 실패'):'')+' → '+(x?.source==='legacy'?'과거 전국 복구: repair / from_month='+m+' / to_month='+m:m===current&&!x?'collect':'repair / from_month='+m+' / to_month='+m))}}const freshness=S.monthFreshness(map.get(current));if(freshness.some(x=>x.state!=='fresh'))lines.push('이번 달 갱신시각 확인: '+freshness.map(x=>x.reason).join(' / ')+' → 전세 포함 collect 또는 매매만 fast. 이미 검증된 월에 repair 불필요.');if(S.guardConsistency(manifest).length)lines.push('전체 집계와 월별 기록 불일치: deploy로 manifest 재생성 후 재확인.');lines.push('파일 검사 오류는 데이터 파일 및 manifest 일치 여부를 먼저 확인. 기존 데이터 삭제 금지.');copy(lines.join('\n'),$('repair'))};
$('refresh').onclick=()=>init();$('run').onclick=run;$('sido').onchange=syncGu;$('check-all').onclick=validateAll;$('author').oninput=()=>{$('report-text').textContent=reportText();$('print-author').textContent=$('author').value.trim()?'작성: '+$('author').value.trim():''};$('copy').onclick=()=>result&&copy(reportText(),$('copy'));$('share').onclick=()=>{if(!result)return;if(result.options.onlyWatch){alert('관심 단지는 브라우저에만 저장됩니다. 다른 사람과 공유할 때는 단지명을 직접 입력해 주세요.');return}const u=new URL(location.href);u.search='';u.searchParams.set('end',S.dateLabel(result.end));for(const k of ['sido','gu','apt'])if(result.options[k])u.searchParams.set(k,result.options[k]);u.hash='';copy(u.href,$('share'))};$('print').onclick=()=>{if(result)window.print()};$('csv').onclick=csv;
async function pollManifest(){if(busy||polling||document.hidden||!manifest)return;polling=true;try{const next=S.checkManifest(await(await request('../manifest.json?poll='+Date.now())).json());if(!busy&&JSON.stringify(next)!==JSON.stringify(manifest))await init();else if(!busy)health()}catch{if(!busy)status('갱신 확인 실패 · 기존 결과 유지','warn')}finally{polling=false}}
setInterval(pollManifest,120000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)pollManifest()});
function syncView(){
 const guard=location.hash==='#data-guard';
 document.documentElement.dataset.view=guard?'guard':'signal';
 $('view-title').textContent=guard?'DATA GUARD':'LAND SIGNAL';
 $('view-subtitle').textContent=guard?'전국 데이터 수집률 · API 원본 검증 · 자동 복구 현황':'공개된 아파트 실거래 자료 기반 · 계약일 비교';
 document.title='RealDash | '+(guard?'DATA GUARD':'LAND SIGNAL');
 if(guard&&manifest&&!busy)health();
 if(!guard&&manifest&&!busy&&!result)run();
}
window.addEventListener('hashchange',syncView);
syncView();init(true);
