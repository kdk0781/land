'use strict';
(()=>{
const M=SmartMatch,A=AptInsight,$=id=>document.getElementById(id),storeKey='realdash-match-v1';
const el=(tag,t,cls)=>{const e=document.createElement(tag);if(t!=null)e.textContent=t;if(cls)e.className=cls;return e};
const fmt=n=>n.toLocaleString('ko-KR'),pct=n=>n==null?'비교 표본 부족':(n>0?'+':'')+n.toFixed(1)+'%',area=n=>n.toFixed(2)+'㎡',money=M.money;
const loader=IndexRecovery.create({validateCatalog:A.prepare});const regionLoader=RegionIndex.create();let db=null,regional=null,result=null,used=null,limit=20,busy=false,searchBusy=false,storageOK=true;
const snapshot=()=>regional?.snapshot||db?.snapshot;
const getDb=f=>regional?regionLoader.database(regional,f.sido,M.prepare):Promise.resolve(db);
let state={rules:[],events:[]};
function read(){try{const x=JSON.parse(localStorage.getItem(storeKey)||'null');if(x&&Array.isArray(x.rules)&&Array.isArray(x.events))return x}catch{storageOK=false}return state}
function write(x){state=x;try{localStorage.setItem(storeKey,JSON.stringify(x))}catch{storageOK=false}$('match-storage').hidden=storageOK}
const options=(id,list,first,value='')=>{const s=$(id);s.replaceChildren(new Option(first,''),...list.map(x=>new Option(x,x)));if(list.includes(value))s.value=value};
const sorted=x=>[...new Set(x)].filter(Boolean).sort((a,b)=>a.localeCompare(b,'ko'));
function regions(){const old=$('match-sido').value;options('match-sido',sorted(regional?regional.d.regions.map(x=>x.sido):db.entries.map(e=>e.sido)),'전국',old);districts()}
function districts(){const old=$('match-gu').value,s=$('match-sido').value;options('match-gu',sorted(regional?(regional.d.regions.find(x=>x.sido===s)?.districts||[]):(db.byRegion.get(s)||[]).map(x=>x.e.gu)),'전체',old);$('match-gu').disabled=!s;$('match-near').disabled=!s||!$('match-gu').value;if($('match-near').disabled)$('match-near').checked=false}
function form(){return M.criteria({sido:$('match-sido').value,gu:$('match-gu').value,q:$('match-query').value,type:$('match-type').value,budget:Number($('match-budget').value)*10000,minBudget:Number($('match-minbudget').value)*10000,area:$('match-area').value,tol:$('match-tol').value,period:$('match-period').value,min:$('match-min').value,near:$('match-near').checked,valueOnly:$('match-value').checked})}
function applyForm(f){$('match-sido').value=f.sido;districts();$('match-gu').value=f.gu;districts();for(const [id,v] of Object.entries({query:f.q,type:f.type,budget:f.budget/10000,minbudget:f.minBudget/10000,area:f.area,tol:f.tol,period:f.period,min:f.min}))$('match-'+id).value=String(v);$('match-near').checked=f.near;$('match-value').checked=f.valueOnly}
function url(r,page){return page+'?'+new URLSearchParams({id:r.e.id,area:r.area})}
function label(f){return [f.sido||'전국',f.gu,f.q,f.type==='rent'?'전세':'매매',money(f.budget)+' 이하',f.area+'㎡ ±'+f.tol+'㎡',f.period+'개월'].filter(Boolean).join(' · ')}
function action(t,href){const a=el('a',t,'match-link');a.href=href;return a}
function card(r){const a=el('article',null,'match-card'),top=el('div',null,'match-card-top'),title=el('div');title.append(el('h3',r.e.name),el('p',[r.e.sido,r.e.gu,r.e.dong,r.e.address].filter(Boolean).join(' '),'ai-muted'));const score=el('div',null,'match-score');score.append(el('strong',r.score+'점'),el('small','조건 적합도'));top.append(title,score);a.append(top);
 const tags=el('div',null,'match-tags');tags.append(el('span',r.inBudget?'예산 이내':'예산 5% 이내 초과',r.inBudget?'match-good':'match-warn'),el('span',r.other?'같은 시·도 대안':'희망 지역'),el('span',r.delta!==null&&r.delta<=-5&&r.count>=3?'주변 대비 낮은 가격':'실거래 비교'));a.append(tags);
 const stats=el('div',null,'match-stats');for(const [k,v] of [[used.type==='sale'?'매매 중위가':'전세 가중평균',money(r.price)],['전용면적',area(r.area)],['거래·계약 표본',fmt(r.count)+'건'],['동일 동 주변 대비',pct(r.delta)]]){const x=el('div');x.append(el('small',k),el('strong',v));stats.append(x)}a.append(stats);
 a.append(el('p',r.reference==null?'동일 동·면적 ±2㎡·다른 단지 3개 미만으로 가격 경쟁력 판단 보류.':'비교 단지 '+r.peers+'개 · 환산 기준 '+money(r.reference)+' · 대상과 동일 면적 환산, 층·준공연도 차이 가능.','ai-muted'));
 const d=el('details'),s=el('summary','점수 구성 보기');d.append(s,el('p','예산 '+r.scores.budget+'/35 · 면적 '+r.scores.area+'/25 · 지역 '+r.scores.region+'/15 · 거래 '+r.scores.activity+'/15 · 비교 가격 '+r.scores.value+'/10 (비교 불가 시 5점)','ai-muted'));a.append(d);
 const links=el('div',null,'match-actions');links.append(action('단지 분석',url(r,'apt.html')),action('지도 위치·주변 비교',url(r,'map.html')+'#match-location'),action('매수 상담 분석',url(r,'consult.html')),action('입지 분석',url(r,'location.html')));a.append(links);return a}
function render(){const host=$('match-results');host.replaceChildren();$('match-more').hidden=true;const ok=result?.ready&&result.rows.length>0;
 for(const id of ['match-print','match-csv'])$(id).disabled=!ok;
 $('match-save').disabled=!result?.ready;
 if(!result?.ready){$('match-summary').textContent=result?.reason||'조건을 입력하고 검색하세요.';$('match-report').replaceChildren();return}
 const w=result.window;$('match-summary').textContent=label(used)+' · '+A.monthText(w[1])+' ~ '+A.monthText(w[2])+' · 대상 단지 '+fmt(result.eligible)+'개 · 조건 충족 '+fmt(result.rows.length)+'개 · 예산 이내 '+fmt(result.within)+'개 · 5% 이내 초과 '+fmt(result.over)+'개 · 같은 시·도 대안 '+fmt(result.near)+'개 · 지번 미확인 제외 '+fmt(result.missing)+'개';
 $('match-scope').textContent=(used.type==='sale'?'정상 매매 중위가':'독립 전세 계약수 가중평균')+' · 최신 공개월 포함(당월 및 최근 신고·정정에 따라 변동 가능) · 조건 충족 면적 중 각 단지 1개 추천 · 현재 매물 호가/판매 가능 여부 아님';
 for(const r of result.rows.slice(0,limit))host.append(card(r));
 if(!result.rows.length)host.append(el('p','조건에 맞는 단지가 없습니다. 면적 범위·예산·최소 거래 건수를 변경하세요.','ai-muted'));
 $('match-more').hidden=result.rows.length<=limit;report();
}
function report(){const h=$('match-report');h.replaceChildren();if(!result?.ready||!result.rows.length)return;h.append(el('h2','SMART MATCH · 중개 상담용 추천 보고서'),el('p',label(used)),el('p',$('match-summary').textContent),el('p',[$('match-office').value,$('match-note').value].filter(Boolean).join(' · ')),el('p',$('match-scope').textContent));const t=el('table'),thead=el('thead'),tr=el('tr');for(const k of ['단지','지역','면적','가격','건수','비교율','점수'])tr.append(el('th',k));thead.append(tr);t.append(thead);const tbody=el('tbody');for(const r of result.rows.slice(0,10)){const row=el('tr');for(const v of [r.e.name,r.e.gu+' '+r.e.dong,area(r.area),money(r.price),r.count,pct(r.delta),r.score+'점'])row.append(el('td',v));tbody.append(row)}t.append(tbody);const wrap=el('div',null,'match-table');wrap.append(t);h.append(wrap,el('p','출처: 국토교통부 실거래 공개자료. 비교는 동일 동·면적 ±2㎡, 다른 단지별 3건 이상 및 3개 이상의 단지를 기준으로 하며 감정평가 또는 매물가격이 아닙니다. 상위 10개 추천; 전체 결과는 CSV.','ai-muted'))}
function download(){if(!result?.ready)return;const rows=[['단지','시도','시군구','동','지번','전용면적(㎡)','가격(만원)','계약수','예산 이내','비교 단지수','주변 대비(%)','적합도','거래 유형','시작월','종료월'],...result.rows.map(r=>[r.e.name,r.e.sido,r.e.gu,r.e.dong,r.e.address,r.area,r.price,r.count,r.inBudget?'예':'아니오',r.peers,r.delta?.toFixed(2),r.score,used.type==='sale'?'매매':'전세',result.window[1],result.window[2]])];const href=URL.createObjectURL(new Blob([M.csv(rows)],{type:'text/csv;charset=utf-8'}));const a=el('a');a.href=href;a.download='RealDash_SMART_MATCH.csv';a.click();setTimeout(()=>URL.revokeObjectURL(href),5000)}
async function search(){if(!snapshot()||busy||searchBusy)return;searchBusy=true;const f=form();$('match-run').disabled=true;$('match-refresh').disabled=true;$('match-save').disabled=true;$('match-summary').textContent='선택 지역 검색 자료 확인 중…';try{const data=await getDb(f);used=f;result=M.search(data,f);limit=20;render()}catch(e){result=null;render();$('match-summary').textContent='검색 자료 확인 실패 · '+e.message}finally{searchBusy=false;$('match-run').disabled=false;$('match-refresh').disabled=false}}
function rulesUI(){state=read();$('match-storage').hidden=storageOK;$('match-rules').replaceChildren();$('match-events').replaceChildren();
 for(const r of state.rules){const item=el('div',null,'match-rule'),t=el('div');t.append(el('strong',r.name),el('small',r.checked?'최근 확인 '+new Date(r.checked).toLocaleString('ko-KR'):'기준 설정 대기'));const b=el('button','조건 불러오기');b.type='button';b.onclick=()=>{if(snapshot()&&!busy&&!searchBusy){applyForm(r.filter);search()}};const del=el('button','삭제');del.type='button';del.onclick=()=>{const x=read();x.rules=x.rules.filter(a=>a.id!==r.id);write(x);rulesUI()};item.append(t,b,del);$('match-rules').append(item)}
 if(!state.rules.length)$('match-rules').append(el('p','검색 후 조건을 저장하면 신규 조건 충족 단지를 확인합니다.','ai-muted'));
 for(const e of state.events.slice(0,100)){const item=el('div',null,'match-event');item.append(el('strong',e.name+' · '+area(e.area)+' · '+money(e.price)),el('small',e.rule+' · '+new Date(e.at).toLocaleString('ko-KR')),action('단지 분석','apt.html?'+new URLSearchParams({id:e.id,area:e.area})));$('match-events').append(item)}
 if(!state.events.length)$('match-events').append(el('p','새 조건 충족 알림이 없습니다.','ai-muted'));
}
function save(){if(!result?.ready)return;const x=read();if(result.within>5000){$('match-alert-status').textContent='조건 충족 단지가 5,000개를 초과합니다. 지역·예산을 좁혀 알림을 저장하세요.';return}if(x.rules.length>=10){$('match-alert-status').textContent='조건은 최대 10개 저장할 수 있습니다.';return}
 if(x.rules.some(r=>JSON.stringify(r.filter)===JSON.stringify(used))){$('match-alert-status').textContent='이미 등록된 조건입니다.';return}
 const rule={id:globalThis.crypto?.randomUUID?.()||String(Date.now()),name:label(used),filter:{...used}},r=M.evaluate(rule,result,snapshot());x.rules.push(r.rule);write(x);rulesUI();$('match-alert-status').textContent='조건 저장 완료 · 현재 충족 단지는 기준으로 저장했습니다.'}
async function evaluateRules(){const task=async()=>{const x=read();let added=0,pending=0;for(let i=0;i<x.rules.length;i++){try{const rule=x.rules[i];if(rule.snapshot===snapshot())continue;const data=await getDb(rule.filter);const r=M.evaluate(rule,M.search(data,rule.filter),snapshot());if(r.pending)pending++;x.rules[i]=r.rule;for(const e of r.events)if(!x.events.some(v=>v.key===e.key)){x.events.unshift(e);added++}}catch{pending++}}x.events=x.events.slice(0,200);write(x);rulesUI();$('match-alert-status').textContent=(added?'새 조건 충족 알림 '+added+'건':'새 알림 없음')+(pending?' · 원본 검증/범위 확인 대기 '+pending+'개 조건':' · 저장 조건 확인 완료')};
 if(navigator.locks?.request)await navigator.locks.request('realdash-smart-match',task);else await task()}
async function load({auto=false}={}){if(busy||searchBusy||auto&&(document.hidden||!read().rules.length))return;busy=true;$('match-refresh').disabled=true;$('match-run').disabled=true;
 try{const prev=snapshot();if(!auto||!prev)$('match-status').textContent='검증된 지역 검색 목록 준비 중…';
 let c;try{const ctx=await regionLoader.open();if(auto&&prev?.endsWith(':'+ctx.manifestSha)){await evaluateRules();return}
 const next=await regionLoader.directory(ctx);if(!regional||regional.snapshot!==next.snapshot)regional=next;db=null;
 $('match-status').textContent=fmt(regional.d.total)+'개 단지 · '+A.monthText(regional.d.months.at(-1)[0])+' 최신 공개 자료 · 지역별 필요할 때 로딩 · '+(next.source==='backup'?'검증 백업':'검증 배포');
 }catch{c=await loader.catalog();const data=await loader.matchIndex(c);db=M.prepare(c,data);regional=null;
 $('match-status').textContent=fmt(db.entries.length)+'개 단지 · '+A.monthText(c.months.at(-1)[0])+' 최신 공개 자료 · 전국 호환 인덱스 사용';}
 regions();if(prev!==snapshot()&&result){result=null;render()}await evaluateRules();
 }catch(e){db=null;regional=null;result=null;render();$('match-status').textContent='추천 자료 확인 실패 · '+e.message+' · 자료 갱신으로 다시 시도하세요.';$('match-alert-status').textContent='검증 실패로 신규 알림 판단 보류.'}finally{busy=false;$('match-refresh').disabled=false;$('match-run').disabled=!snapshot()}}
 $('match-form').addEventListener('submit',e=>{e.preventDefault();search()});$('match-sido').onchange=districts;$('match-gu').onchange=districts;$('match-refresh').onclick=()=>load();$('match-alert-refresh').onclick=()=>load();$('match-more').onclick=()=>{limit+=20;render()};$('match-save').onclick=save;$('match-print').onclick=()=>{report();window.print()};$('match-csv').onclick=download;for(const id of ['match-office','match-note'])$(id).oninput=report;
 $('match-clear').onclick=()=>{const x=read();x.events=[];write(x);rulesUI()};$('theme').onclick=()=>{const r=document.documentElement;r.dataset.theme=r.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('theme',r.dataset.theme)}catch{}};
 window.addEventListener('storage',e=>{if(e.key===storeKey)rulesUI()});document.addEventListener('visibilitychange',()=>{if(!document.hidden)load({auto:true})});setInterval(()=>load({auto:true}),120000);rulesUI();load();
})();
