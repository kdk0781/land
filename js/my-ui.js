'use strict';
(()=>{
const A=AptInsight,M=MyInsight,$=id=>document.getElementById(id),el=(tag,t,cls)=>{const n=document.createElement(tag);if(t!=null)n.textContent=t;if(cls)n.className=cls;return n};
const fmt=n=>n==null?'—':Number(n).toLocaleString('ko-KR',{maximumFractionDigits:1}),money=n=>n==null?'—':(n/10000).toFixed(2)+'억',pct=n=>n==null?'—':(n>0?'+':'')+n.toFixed(1)+'%',loc=e=>[e.sido,e.gu,e.dong,e.address?'지번 '+e.address:'지번 미확인'].join(' · '),date=n=>n?String(n).replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3'):'—';
const localTime=s=>s?new Date(s).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}):'—';
let catalog,entries=[],byId=new Map(),cache=new Map(),selected=null,analysis=null,refreshing=false,runToken=0,queryTimer;
const status=t=>{$('mi-status').textContent=t;$('mi-storage').hidden=!M.storageError()};
function button(t,fn){const b=el('button',t);b.type='button';b.onclick=fn;return b}
function link(t,href){const a=el('a',t,'mi-link');a.href=href;return a}
function aptLink(id,area){return 'apt.html?'+new URLSearchParams({id,area})}
function address(e){return e?loc(e):'현재 목록에서 확인되지 않는 단지'}
function display(x){return byId.get(x.id)?.name||'목록 미확인 단지'}
const loader=IndexRecovery.create({validateCatalog:A.prepare});

async function detail(id,c=catalog){const path=c?.buckets[A.bucket(id)];if(!path)throw Error('자료 파일 없음');if(!cache.has(path)){const p=loader.detail(path,c).then(d=>{if(d.schema!==1||!d.units)throw Error('자료 형식 오류');return d.units});cache.set(path,p);p.catch(()=>{if(cache.get(path)===p)cache.delete(path)});while(cache.size>32)cache.delete(cache.keys().next().value)}return A.validateDetail((await cache.get(path))[id])}
function blank(host,message){host.replaceChildren(el('p',message,'ai-muted'))}
function renderLists(){
 const s=M.read();$('mi-count').textContent=s.favorites.length;$('mi-alert-count').textContent=s.alerts.length;$('mi-recent-count').textContent=s.recent.length;$('mi-storage').hidden=!M.storageError();
 const fav=$('mi-favorites');fav.replaceChildren();if(!s.favorites.length)blank(fav,'아직 등록된 관심 단지가 없습니다. APT INSIGHT 또는 아래 검색에서 등록하세요.');
 for(const f of s.favorites){const box=el('article',null,'mi-item'),top=el('header'),name=el('div');name.append(el('strong',display(f)+' · '+f.area.toFixed(2)+'㎡'),el('p',address(byId.get(f.id))));top.append(name,button('해제',()=>{M.toggle(f.id,f.area);renderLists();syncSave()}));box.append(top);
 const base=f.baseline;box.append(el('p','기준가 '+money(base?.price)+' · 최근 확인 '+money(f.last?.price)+' ('+date(f.last?.date)+')'),el('p',(f.status||'가격 확인 대기')+' · '+localTime(f.checked)));
 if(globalThis.SmartAlertUI)box.append(SmartAlertUI.configure(f,renderLists,status));else{const label=el('label','알림 변동률 (%)'),input=el('input');input.type='number';input.min='0.1';input.max='100';input.step='0.1';input.value=String(f.threshold||3);const apply=button('저장',()=>{if(!M.threshold(f.id,f.area,input.value)){status('변동률은 0.1~100%로 입력하세요.');return}renderLists();status('알림 설정을 저장했습니다. 다음 확인 때 기준가를 새로 설정합니다.')});label.append(input,apply);box.append(label);}
 const actions=el('div',null,'mi-actions');actions.append(link('단지 분석',aptLink(f.id,f.area)),button('시세 보고서',()=>choose(f.id,f.area,true)));box.append(actions);fav.append(box)}
 if(globalThis.SmartAlertUI)SmartAlertUI.renderInbox(s,display,aptLink);else{const alerts=$('mi-alerts');alerts.replaceChildren();if(!s.alerts.length)blank(alerts,'기록된 변동 알림이 없습니다.');
 for(const a of s.alerts){const box=el('div',null,'mi-item');box.append(el('strong',display(a)+' · '+a.area.toFixed(2)+'㎡'),el('strong',a.message,a.delta>=0?'mi-positive':'mi-negative'),el('p',money(a.previous?.price)+' ('+date(a.previous?.date)+') → '+money(a.now?.price)+' ('+date(a.now?.date)+')'),el('p',localTime(a.at)),link('단지 분석',aptLink(a.id,a.area)));alerts.append(box)}}
 const recent=$('mi-recent');recent.replaceChildren();if(!s.recent.length)blank(recent,'최근 조회한 단지가 없습니다.');
 for(const r of s.recent){const box=el('div',null,'mi-item');box.append(el('strong',display(r)+' · '+r.area.toFixed(2)+'㎡'),el('p',address(byId.get(r.id))+' · '+localTime(r.at)));const actions=el('div',null,'mi-actions');actions.append(link('단지 분석',aptLink(r.id,r.area)),button('보고서',()=>choose(r.id,r.area,true)));box.append(actions);recent.append(box)}
}
async function batch(items,fn,n=4){const out=[];for(let i=0;i<items.length;i+=n)out.push(...await Promise.all(items.slice(i,i+n).map(fn)));return out}
async function refresh(){if(refreshing)return;refreshing=true;$('mi-refresh').disabled=true;status('공개 목록과 관심 단지 가격을 확인 중입니다.');
 try{const c=await loader.catalog(),prepared=A.prepare(c);catalog=c;entries=prepared;byId=new Map(entries.map(e=>[e.id,e]));renderLists();const saved=M.read().favorites.slice();let failure=0,changes=0,pending=0,paused=0,newAlerts=[];
 await batch(saved,async f=>{try{const e=byId.get(f.id),S=globalThis.SmartAlert;
 if(S&&!S.rules(f).enabled){paused++;await S.apply(f.id,f.area,{price:null,reason:'일시 중지'});return}
 if(!e||!e.areas.includes(f.area)){pending++;if(S)await S.apply(f.id,f.area,{price:null,reason:'공개 목록에서 단지·면적 확인 필요'});return}
 const d=await detail(f.id,c);if(S){const o=S.observed(d,f.area,c,{known:!!e.address});if(!o.price)pending++;const ev=await S.apply(f.id,f.area,o);newAlerts.push(...ev);changes+=ev.length}
 else{const snap=M.snapshot(d,f.area,c);if(!snap)pending++;if(M.applyAlert(f.id,f.area,snap))changes++}
 }catch{failure++}});
 globalThis.SmartAlertUI?.notify(newAlerts);
 renderLists();status((loader.source(c)==='backup'?'복구 경로 이용 중 · ':'')+fmt(c.total)+'개 단지 · '+A.monthText(c.months[0][0])+' ~ '+A.monthText(c.months.at(-1)[0])+' · '+(globalThis.SmartAlert?'새 알림':'가격 변화')+' '+changes+'건 · 일시 중지 '+paused+'건 · 확인 대기 '+pending+'건 · 조회 실패 '+failure+'건 · '+localTime(new Date().toISOString())+IndexRecovery.sanitizationText(c));
 if(!selected){const p=new URLSearchParams(location.search);if(byId.has(p.get('id')))choose(p.get('id'),Number(p.get('area')),true)}
 if(analysis&&analysis.catalog!==c&&analysis.version!==version(c)){invalidate('새 공개 자료가 감지되었습니다. 분석을 다시 실행해 주세요.')}
 }catch(e){status('목록 확인 실패: '+e.message+' · 기존 관심 기록은 보존됩니다.');renderLists()}
 finally{refreshing=false;$('mi-refresh').disabled=false}}
function version(c){return JSON.stringify([c.months,c.sanitization||null,c.buckets])}
function invalidate(message='분석 실행을 눌러 주세요.'){++runToken;analysis=null;$('mi-print').disabled=true;$('mi-csv').disabled=true;blank($('mi-benchmark'),message);blank($('mi-report'),message);$('mi-analysis-status').textContent=''}
function syncSave(){if(!selected)return;const area=Number($('mi-area').value),saved=M.has(selected.id,area);$('mi-save').textContent=saved?'★ 관심 해제':'☆ 관심 등록';$('mi-save').setAttribute('aria-pressed',String(saved));$('mi-apt').href=aptLink(selected.id,area);if($('mi-consult-link'))$('mi-consult-link').href='consult.html?'+new URLSearchParams({id:selected.id,area});if($('mi-location-link'))$('mi-location-link').href='location.html?'+new URLSearchParams({id:selected.id,area})}
function choose(id,area,run=false){const e=byId.get(id);if(!e){status('현재 공개 목록에 없는 단지입니다.');return}selected=e;const opts=e.areas.map(a=>new Option(a.toFixed(2)+'㎡',a));$('mi-area').replaceChildren(...opts);$('mi-area').value=String(e.areas.includes(area)?area:e.areas.reduce((a,b)=>Math.abs(a-84.95)<=Math.abs(b-84.95)?a:b));$('mi-area').disabled=false;$('mi-run').disabled=false;$('mi-save').disabled=false;$('mi-selected').textContent=e.name+' · '+loc(e);M.recent(id,Number($('mi-area').value));syncSave();renderLists();invalidate();if(run)execute()}
function search(){const q=$('mi-query').value.trim(),host=$('mi-results');host.replaceChildren();if(!q||!catalog)return;const r=A.search(entries,q,'','',20);if(!r.total){blank(host,'검색 결과가 없습니다.');return}for(const e of r.entries)host.append(button(e.name+' · '+loc(e),()=>{choose(e.id,84.95);host.replaceChildren()}));if(r.total>20)host.append(el('p',fmt(r.total)+'개 중 20개 표시 · 지역명이나 지번을 추가하세요.','ai-muted'))}
function table(headers,rows){const wrap=el('div',null,'ai-scroll'),t=el('table'),head=el('thead'),r=el('tr'),body=el('tbody');for(const h of headers)r.append(el('th',h));head.append(r);for(const row of rows){const tr=el('tr');for(const v of row)tr.append(el('td',String(v??'—')));body.append(tr)}t.append(head,body);wrap.append(t);return wrap}
function kpis(values){const box=el('div',null,'ai-kpis');for(const [k,v,n] of values){const card=el('div',null,'ai-kpi');card.append(el('small',k),el('strong',v),el('span',n));box.append(card)}return box}
const rowPeer=p=>[p.name,p.area.toFixed(2)+'㎡',p.count,fmt(p.unit)+'만원/㎡',money(p.median)];
function benchmarkView(a){const b=a.benchmark,box=el('div');box.append(el('p',a.range+' · '+a.coverage+IndexRecovery.sanitizationText(a.catalog),'ai-muted'));
 if(!b){box.append(el('p',a.reason,'mi-notice'));return box}
 box.append(kpis([['대상 ㎡당 중위가',fmt(b.subject.unit)+'만원',b.subject.count+'건'],['비교 단지 ㎡당 중위가',b.reference==null?'—':fmt(b.reference)+'만원',b.peers.length+'개 단지 · '+b.transactions+'건'],['비교 기준 대비',pct(b.delta),b.delta==null?'표본 부족 · 판단 보류':b.delta<0?'비교 기준보다 낮음':b.delta>0?'비교 기준보다 높음':'비교 기준과 동일']]));
 box.append(el('p','대상과 비교 단지별 정상 매매 3건 이상, 비교 단지 3곳 이상 필요. 후보 '+a.candidates+'곳 중 최대 20곳(전체 기간 거래건수 상위)을 조회했고 '+a.failed+'곳 조회 실패. 단지별 ㎡당 중위가에 동일 가중치를 적용했습니다.','ai-muted'));
 if(b.peers.length)box.append(table(['비교 단지','전용면적','매매 건수','㎡당 중위가','거래 중위가'],b.peers.map(rowPeer)));
 box.append(el('p','비교 지표는 참고용입니다. 층·향·연식·수리 상태·입지·거래 조건 등을 보정하지 않으며 실제 매물의 적정가나 투자 수익을 보장하지 않습니다.','mi-notice'));return box}
async function execute(){
 if(!selected||!catalog)return;invalidate('분석 자료를 읽는 중입니다.');const token=runToken,e=selected,c=catalog,area=Number($('mi-area').value),period=Number($('mi-period').value),months=c.months.map(m=>m[0]),end=months.at(-1),start=months[Math.max(0,months.length-period)],range=A.monthText(start)+' ~ '+A.monthText(end);
 $('mi-analysis-status').textContent='거래 자료 및 유사 단지 확인 중…';try{const d=await detail(e.id,c);if(token!==runToken)return;const tradeOK=M.verified(c,start,end,2),rentOK=M.verified(c,start,end,3),m=A.metrics(d,area,start,end,false);
 const a={e,area,range,start,end,catalog:c,version:version(c),m,coverage:'매매 '+(tradeOK?'검증 완료':'검증 대기')+' · 전세 '+(rentOK?'검증 완료':'검증 대기'),benchmark:null,reason:'',date:new Date().toISOString(),failed:0,candidates:0};
 if(!tradeOK)a.reason='선택 기간 매매 원본 검증이 완료되지 않아 가격 비교를 보류합니다.';
 else if(!e.address)a.reason='지번 미확인 단지는 동일 단지 판별이 어려워 비교하지 않습니다.';
 else{const candidates=M.peerCandidates(entries,e,area);a.candidates=candidates.length;const peers=await batch(candidates.slice(0,20),async p=>{try{return {...p,detail:await detail(p.entry.id,c)}}catch{a.failed++;return {...p,detail:null}}});if(token!==runToken)return;a.benchmark=M.benchmark(e,area,d,peers,start,end)}
 if(catalog!==c&&version(catalog)!==version(c)){invalidate('새 자료가 반영됐습니다. 다시 분석해 주세요.');return}
 if(globalThis.DealInsight)a.deal=DealInsight.analyze(d,area,c,{end,period,known:!!e.address});analysis=a;$('mi-benchmark').replaceChildren(benchmarkView(a));$('mi-analysis-status').textContent='분석 완료 · '+localTime(a.date);$('mi-print').disabled=false;$('mi-csv').disabled=false;renderReport();
 }catch(e){if(token===runToken){invalidate('분석 실패: '+e.message+' · 다시 시도하세요.')}}}
function renderReport(){if(!analysis)return;const a=analysis,m=a.m,r=$('mi-report');r.replaceChildren();r.append(el('h2','아파트 실거래 시세 분석 보고서 PRO'),el('p',a.e.name+' · '+a.area.toFixed(2)+'㎡ · '+loc(a.e)),el('p','작성 '+localTime(a.date)+' · 분석 기간 '+a.range+' · '+a.coverage+IndexRecovery.sanitizationText(a.catalog),'ai-muted'));
 const office=$('mi-office').value.trim(),agent=$('mi-agent').value.trim(),note=$('mi-note').value.trim();if(office||agent)r.append(el('p',[office,agent].filter(Boolean).join(' · ')));
 r.append(kpis([['최근 매매가',money(m.latest),date(m.latestDate)],['기간 매매 중위가',money(m.median),m.count+'건'],['최근 월평균 전세가',money(m.recentRent?.rent),m.recentRent?A.monthText(m.recentRent.ym):'자료 없음'],['동일월 전세가율',m.paired?m.paired.ratio.toFixed(1)+'%':'—',m.paired?A.monthText(m.paired.ym):'비교 불가'],['기간 최고 / 최저',money(m.max)+' / '+money(m.min),'정상 매매 기준'],['전세 계약 수',fmt(m.rentTotal)+'건','단지·면적별 집계']]),el('h3','월별 가격 추이'),table(['월','매매 중위가','매매 건수','전세 평균','전세 건수'],m.timeline.map(t=>[A.monthText(t.ym),money(t.sale),t.tradeCount,money(t.rent),t.rentCount])),el('h3','주변 단지 비교'),benchmarkView(a));
 if(a.deal&&globalThis.DealUI){const offer=$('mi-offer')?.value,price=offer?Number(offer)*10000:null;r.append(el('h3','DEAL INTELLIGENCE · '+($('mi-consult')?.value||'일반 시세 상담')),DealUI.view(a.deal,price))}
 if(note)r.append(el('h3','상담 메모'),el('p',note));
 r.append(el('p','자료: 국토교통부 실거래 공개자료 / RealDash. 정상 거래만 가격 분석에 포함. 전세는 개별 계약이 아닌 월별 집계입니다. 신고 및 정정 시차가 있으며 감정평가서·매물 호가·중개대상물 확인설명서를 대체하지 않습니다.','ai-muted'))}
function exportCSV(){if(!analysis)return;const a=analysis,m=a.m,b=a.benchmark,rows=[['RealDash 시세 분석 보고서'],['단지',a.e.name],['주소',loc(a.e)],['면적',a.area],['기간',a.range],['작성',localTime(a.date)],['검증',a.coverage],['면적 분석',IndexRecovery.sanitizationText(a.catalog).trim()],['최근 매매가(만원)',m.latest],['매매 중위가(만원)',m.median],['전세 최근 월평균(만원)',m.recentRent?.rent],['동일월 전세가율(%)',m.paired?.ratio],['비교 기준 대비(%)',b?.delta],['비교 단지 수',b?.peers.length],['중개사무소',$('mi-office').value],['담당자',$('mi-agent').value],['상담 메모',$('mi-note').value],[],['월','매매 중위가(만원)','매매 건수','전세 평균(만원)','전세 건수'],...m.timeline.map(t=>[A.monthText(t.ym),t.sale,t.tradeCount,t.rent,t.rentCount]),[],['비교 단지','면적','건수','㎡당 중위가(만원)','매매 중위가(만원)'],...(b?.peers||[]).map(p=>[p.name,p.area,p.count,p.unit,p.median])];if(a.deal){const p=a.deal.price,r=a.deal.records,t=a.deal.activity;rows.push([],['DEAL INTELLIGENCE'],['상담 구분',$('mi-consult')?.value],['상담 가격(억원)',$('mi-offer')?.value],['가격 분석 기간',A.monthText(p.start)+' ~ '+A.monthText(p.end)],['가격 범위 하단(만원)',p.low],['가격 중위가(만원)',p.mid],['가격 범위 상단(만원)',p.high],['가격 표본',p.count],['가격 판단',p.ready?'참고 범위':p.reason],['신고가·신저가',r.signal],['거래량 최근 3개월',t.recent],['거래량 이전 3개월',t.prior],['거래량 변화(%)',t.delta],['상담 가격 비교',DealInsight.position(p,Number($('mi-offer')?.value)*10000)?.label]);}const u=URL.createObjectURL(new Blob([M.csv(rows)],{type:'text/csv;charset=utf-8'})),l=el('a');l.href=u;l.download='RealDash_시세분석_'+a.e.name.replace(/[\\/:*?"<>|]/g,'_')+'.csv';l.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
$('mi-refresh').onclick=refresh;$('mi-query').oninput=()=>{clearTimeout(queryTimer);queryTimer=setTimeout(search,170)};$('mi-area').onchange=()=>{if(selected){M.recent(selected.id,Number($('mi-area').value));syncSave();renderLists();invalidate()}};$('mi-period').onchange=()=>invalidate();$('mi-run').onclick=execute;
$('mi-save').onclick=()=>{if(!selected)return;const area=Number($('mi-area').value);if(!M.has(selected.id,area)&&M.read().favorites.length>=M.MAX){status('관심 단지 최대 60개입니다. 기존 단지를 해제해 주세요.');return}const id=selected.id,saved=M.toggle(id,area);syncSave();renderLists();if(saved){const c=catalog;detail(id,c).then(async d=>{if(M.has(id,area)&&catalog===c){if(globalThis.SmartAlert)await SmartAlert.apply(id,area,SmartAlert.observed(d,area,c,{known:!!byId.get(id)?.address}));else M.applyAlert(id,area,M.snapshot(d,area,c));renderLists()}}).catch(()=>status('관심 단지를 등록했습니다. 가격은 다음 확인 때 조회합니다.'))}};
$('mi-clear-alerts').onclick=()=>{if(confirm('알림 기록만 삭제할까요? 관심 단지와 설정, 감지 기준은 유지됩니다.')){M.change(s=>s.alerts=[]);renderLists()}};$('mi-clear-recent').onclick=()=>{if(confirm('최근 조회 기록을 삭제할까요?')){M.change(s=>s.recent=[]);renderLists()}};
for(const id of ['mi-office','mi-agent','mi-note','mi-offer','mi-consult'])if($(id))$(id).oninput=$(id).onchange=renderReport;
$('mi-print').onclick=()=>{if(analysis){renderReport();window.print()}};$('mi-csv').onclick=exportCSV;
$('theme').onclick=()=>{const r=document.documentElement;r.dataset.theme=r.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('theme',r.dataset.theme)}catch{}};
window.addEventListener('storage',e=>{if(e.key===M.KEY){renderLists();syncSave()}});document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});setInterval(()=>{if(!document.hidden)refresh()},120000);
globalThis.SmartAlertUI?.init();renderLists();refresh();
})();
