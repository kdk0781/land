/* RealDash shared navigation, theme coordination and read-only data coverage audit.
   Existing page scripts remain responsible for data collection and analysis. */
(function(){
'use strict';
const validMonth=n=>Number.isInteger(n)&&n>=200001&&n<=209912&&n%100>=1&&n%100<=12;
const nextMonth=n=>n%100===12?(Math.floor(n/100)+1)*100+1:n+1;
const monthLabel=n=>String(n).replace(/^(\d{4})(\d{2})$/,'$1.$2');
const validCount=(n,max)=>Number.isInteger(n)&&n>=0&&n<=max;
function summarize(manifest,start,current){
 if(!validMonth(start)||!validMonth(current)||current<start||!Array.isArray(manifest?.months))return null;
 const entries=new Map(manifest.months.map(m=>[m.month,m]));
 const result={start,end:current,months:0,expected:0,trade:0,rent:0,unknownTrade:[],unknownRent:[],unknownMonth:[],legacyRent:[],unpublished:[],stagedTrade:0,stagedRent:0,unverifiedExpected:0,unknownDenominator:0};
 for(let month=start;month<=current;month=nextMonth(month)){
   result.months++;
   const m=entries.get(month),c=m?.coverage;
   if(m?.source!=='molit'||!c||!Number.isInteger(c.expected)||c.expected<=0){
     result.unknownMonth.push(month);result.unknownTrade.push(month);result.unknownRent.push(month);
     const n=m?.targetDistricts??m?.recoveryProgress?.expected;
     if(Number.isInteger(n)&&n>0){
       result.unverifiedExpected+=n;
       const p=m?.recoveryProgress;
       if(p?.expected===n&&validCount(p.fresh,n)&&validCount(p.rentFresh,n)){
         result.stagedTrade+=p.fresh;result.stagedRent+=p.rentFresh;
       }
     }else result.unknownDenominator++;
     if(m?.source==='legacy')result.unpublished.push(month);
     continue
   }
   const n=c.expected;result.expected+=n;
   if([c.fresh,c.available,c.failed].every(x=>validCount(x,n))){
     const pending=Array.isArray(c.pendingTrade)?c.pendingTrade.length:0;
     result.trade+=Math.max(0,Math.min(c.fresh,c.available,n-c.failed,n-pending));
   }else result.unknownTrade.push(month);
   if(validCount(c.rentAvailable,n)&&validCount(c.rentFailed,n)&&(c.rentFresh==null||validCount(c.rentFresh,n))){
     const pending=Array.isArray(c.pendingRent)?c.pendingRent.length:0;
     const fresh=c.rentFresh??c.rentAvailable;
     if(c.rentFresh==null)result.legacyRent.push(month);
     result.rent+=Math.max(0,Math.min(fresh,c.rentAvailable,n-c.rentFailed,n-pending));
   }else result.unknownRent.push(month)
 }
 result.tradePct=result.expected&&!result.unknownTrade.length?result.trade/result.expected*100:null;
 result.rentPct=result.expected&&!result.unknownRent.length?result.rent/result.expected*100:null;
 const a=manifest.integrity,scope=a?.scopeStart===start&&a?.scopeEnd===current&&a?.months===result.months;
 const calculated=result.expected+result.unverifiedExpected;
 const total=scope&&validCount(a.expected,Number.MAX_SAFE_INTEGER)&&a.expected>=calculated?a.expected:null;
 result.fullExpected=result.unknownDenominator?total:calculated;
 // Do not display a misleading 100% if published aggregation contradicts monthly data.
 if(scope&&(!Number.isInteger(a.expected)||(!result.unknownDenominator&&a.expected!==calculated)||a.expected<calculated||a.publishedTrade!==result.trade||a.publishedRent!==result.rent)){
   result.aggregateMismatch=true;result.tradePct=null;result.rentPct=null;result.fullExpected=null;
 }
 result.verifiedTradePct=result.fullExpected&&!result.unknownTrade.some(m=>!result.unknownMonth.includes(m))?result.trade/result.fullExpected*100:null;
 result.verifiedRentPct=result.fullExpected&&!result.unknownRent.some(m=>!result.unknownMonth.includes(m))?result.rent/result.fullExpected*100:null;
 return result;
}
if(typeof module==='object'&&module.exports){module.exports={summarize,monthLabel};return}
if(typeof document==='undefined')return;
const root=document.documentElement;
function themeSync(){
 const dark=root.dataset.theme==='dark';
 const btn=document.getElementById('theme-toggle')||document.getElementById('theme');
 if(btn){btn.textContent=dark?'☀':'☾';btn.setAttribute('aria-label',dark?'라이트 모드로 변경':'다크 모드로 변경');btn.title=btn.getAttribute('aria-label')}
 const meta=document.querySelector('meta[name="theme-color"]');if(meta)meta.content=dark?'#0b1422':'#f2f5fa';
}
function activeNav(){
 const view=root.dataset.suite;
 const active=view==='signal'&&location.hash==='#data-guard'?'guard':view;
 for(const a of document.querySelectorAll('.rd-suite-nav [data-suite-page]')){
  const selected=a.dataset.suitePage===active;a.classList.toggle('is-current',selected);
  if(selected)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')
 }
}
function renderAudit(){
 const host=document.getElementById('coverage-audit');if(!host)return;
 // The LAND SIGNAL script owns its published manifest. Reading the
 // same in-memory manifest avoids introducing extra requests or stale caches.
 if(typeof manifest==='undefined'||!manifest)return;
 const current=Number(new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit'}).format(new Date()).replace('-',''));
 const r=summarize(manifest,202504,current);
 if(!r){host.hidden=true;return}
 const num=v=>v.toLocaleString('ko-KR'),pct=v=>v===null?'미확인':v===100?'100%':(Math.floor(v*100)/100).toFixed(2)+'%';
 function card(label,p,ok,unknown,verified,staged){
  const known=p!==null,complete=p===100;
  const display=known?p:verified;
  const total=known?r.expected:r.fullExpected;
  return '<div class="rd-audit-card"><small>'+label+'</small><strong class="'+(complete?'is-complete':'is-partial')+'">'+pct(display)+'</strong><div class="rd-audit-bar" aria-hidden="true"><i style="width:'+(display??0)+'%"></i></div><p>'+(total!=null?'공개 확인 '+num(ok)+' / '+num(total)+'개 지역·월': '공개 확인 '+num(ok)+'개 지역·월')+'</p><p>'+(known?'남은 수집 '+num(r.expected-ok)+'건': '전체 확인 대기 '+unknown.length+'개월'+(staged?' · 별도 수집 완료 '+num(staged)+'건':''))+'</p></div>';
 }
 host.innerHTML=card('전국 매매 수집률',r.tradePct,r.trade,r.unknownTrade,r.verifiedTradePct,r.stagedTrade)+card('전국 전세 수집률',r.rentPct,r.rent,r.unknownRent,r.verifiedRentPct,r.stagedRent)+
 '<p class="rd-audit-meta">'+(r.aggregateMismatch?'월별 수집 기록과 전체 집계 불일치 · 확인 필요<br>':'')+monthLabel(r.start)+' ~ '+monthLabel(r.end)+' · 전체 '+r.months+'개월'+(r.unpublished.length?' · 과거 전국 자료 교체 대기 '+r.unpublished.length+'개월. 해당 월은 매매·전세 모두 완료 후 공개합니다.':'')+'<br>수집률은 월별 대상 지역의 자료 확보 여부입니다. 아직 신고되지 않은 거래까지 포함한다는 뜻은 아닙니다.'+(r.legacyRent.length?' 일부 이전 월의 전세는 수집 성공 기록 기준입니다.':'')+'</p>';
 host.hidden=false;
}
function init(){
 themeSync();activeNav();
 for(const b of document.querySelectorAll("[data-rd-top]"))b.addEventListener("click",()=>window.scrollTo({top:0,behavior:"auto"}));
 if(typeof MutationObserver==='function'){
   new MutationObserver(themeSync).observe(root,{attributes:true,attributeFilter:['data-theme']});
   const kpis=document.getElementById('health-kpis');
   if(kpis)new MutationObserver(renderAudit).observe(kpis,{childList:true,subtree:true});
 }
 renderAudit();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
window.addEventListener('hashchange',activeNav);
window.addEventListener('storage',e=>{if(e.key==='theme'){const v=e.newValue;if(v==='dark'||v==='light')root.dataset.theme=v;else root.dataset.theme=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';themeSync()}});
})();

/* v3.2 UI enhancement — progressive enhancement, no API calls or data writes. */
(function(){
'use strict';
const clean=t=>String(t||'').replace(/\s+/g,' ').trim();
function statusPreview(value){
 const text=clean(value), parts=text.split(/\s+·\s+/).filter(Boolean);
 if(text.length<76)return '';
 // Do not downplay warnings. Ordinary zero counters are not warnings.
 const alert=text.replace(/(?:확인 대기|조회 실패|오류|누락|남은 수집|미확인)\s*0\s*(?:건|개|개월)?/g,'');
 if(/실패|오류|불일치|누락|미확인|확인 필요|확인 불가|검증 대기|수집 대기|미완료|읽지 못|다시 시도|잠정|일부 실패/.test(alert))return '';
 if(parts.length<3)return '';
 const first=parts.slice(0,2);
 const caution=parts.slice(2).filter(s=>/분석 제외|복구 경로|원본 보존|신고 진행|신고 시차/.test(s));
 const selected=[...new Set(first.concat(caution))];
 if(selected.length>=parts.length)return '';
 return selected.join(' · ')+' · 외 '+(parts.length-selected.length)+'개 항목';
}
function isLoading(value){
 const t=clean(value);
 if(/실패|오류|불가|못했습니다|다시 시도|완료|정상/.test(t))return false;
 return /(?:확인(?:하는)?|준비(?:하는|하고)?|읽는|불러오는|불러오고|로딩|검사|분석|갱신|조회|처리)\s*중(?:입니다|이에요|…|\.\.\.|\s|$)|준비하고 있습니다|확인하고 있습니다|불러오고 있습니다|데이터 로드\s*\d+\s*\//.test(t);
}
function compactState(previous,scroll,wide){
 return !!wide&&(scroll<90?false:scroll>440?true:!!previous);
}
if(typeof module==='object'&&module.exports){Object.assign(module.exports,{statusPreview,isLoading,compactState});return}
if(typeof document==='undefined'||typeof window==='undefined'||!document.documentElement)return;
const root=document.documentElement;
const $=id=>document.getElementById(id);
const node=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
const mobileQuery=()=>window.matchMedia('(max-width:760px)');
const desktopQuery=()=>window.matchMedia('(min-width:1101px)');
const statusIds=new Set(['data-status','live-status','index-status','status','map-status','map-detail-status','mi-status','mi-live','mi-analysis-status','health-note','detail-note']);
const loadIds=new Set(['index-status','status','map-status','map-detail-status','mi-status','mi-live','mi-analysis-status','empty-detail']);
const statuses=new WeakMap(), tables=new WeakMap();
let navPanel,navMore,navHost,navLinks=[],headerReady=false,compact=false,scheduled=false,tableCounter=0;
function activePage(){return root.dataset.suite==='signal'&&location.hash==='#data-guard'?'guard':root.dataset.suite}
const labels={realdash:['홈','실거래 시세표','home'],signal:['시장','LAND SIGNAL','chart'],lab:['시장 분석','MARKET LAB','chart'],apt:['단지','APT INSIGHT','building'],my:['관심 단지','MY INSIGHT','star'],map:['지도','SMART MAP','map'],guard:['데이터 상태','DATA GUARD','shield'],match:['맞춤 추천','SMART MATCH','star'],consult:['상담','SMART CONSULT','building'],location:['입지','SMART LOCATION','map']};
const paths={home:'M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z',chart:'M4 19V5M4 19h16M8 15l4-5 4 2 4-6',building:'M4 21V7l8-4 8 4v14M2 21h20M9 9h1m4 0h1m-6 4h1m4 0h1m-6 4h1m4 0h1',star:'m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9z',map:'m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zm6-3v15m6-12v15',shield:'M12 3 4 6v6c0 4 4 7.5 8 9 4-1.5 8-5 8-9V6zm-4 9 3 3 5-6',more:'M5 12h.01M12 12h.01M19 12h.01'};
function icon(name){
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),p=document.createElementNS(ns,'path');
 svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');svg.setAttribute('fill','none');svg.setAttribute('stroke','currentColor');svg.setAttribute('stroke-width',name==='more'?'3.5':'1.8');svg.setAttribute('stroke-linecap','round');svg.setAttribute('stroke-linejoin','round');p.setAttribute('d',paths[name]);svg.append(p);return svg;
}
function setMore(open,focus=false){
 if(!navPanel)return;navPanel.hidden=!open;navMore.setAttribute('aria-expanded',String(open));
 if(focus)navMore.focus();
}
function updateNav(){
 if(!navHost)return;
 const active=activePage();
 for(const a of navLinks){const on=a.dataset.rdPage===active;a.classList.toggle('is-current',on);if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')}
 navMore.classList.toggle('is-current',['lab','my','guard','match','consult','location'].includes(active));
}
function installNav(){
 const links=[...document.querySelectorAll('.rd-suite-nav a[data-suite-page]')];
 if(links.length<7||$('rd-mobile-nav'))return;
 const href=new Map(links.map(a=>[a.dataset.suitePage,a.getAttribute('href')]));
 if(Object.keys(labels).some(k=>!['match','consult','location'].includes(k)&&!href.get(k)))return;
 navHost=node('nav','rd-mobile-nav');navHost.id='rd-mobile-nav';navHost.setAttribute('aria-label','모바일 서비스 메뉴');
 const row=node('div','rd-mobile-row');
 const create=(key,full)=>{const a=node('a','rd-mobile-link');a.href=href.get(key);a.dataset.rdPage=key;a.setAttribute('aria-label',labels[key][1]);a.append(icon(labels[key][2]),node('span','',labels[key][full?1:0]));navLinks.push(a);a.addEventListener('click',()=>setMore(false));return a};
 for(const k of ['realdash','signal','apt','map'])row.append(create(k,false));
 navMore=node('button','rd-mobile-link');navMore.type='button';navMore.append(icon('more'),node('span','','더보기'));navMore.setAttribute('aria-controls','rd-mobile-more');navMore.setAttribute('aria-expanded','false');row.append(navMore);
 navPanel=node('div','rd-mobile-more');navPanel.id='rd-mobile-more';navPanel.hidden=true;
 for(const k of ['lab','my','match','consult','location','guard'])if(href.has(k))navPanel.append(create(k,true));
 navMore.addEventListener('click',()=>setMore(navPanel.hidden));
 document.addEventListener('pointerdown',e=>{if(!navPanel.hidden&&!navHost.contains(e.target))setMore(false)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!navPanel.hidden){e.preventDefault();setMore(false,true)}});
 navHost.append(navPanel,row);document.body.append(navHost);root.classList.add('rd-mobile-ready');updateNav();
}
function updateCompact(){
 const next=compactState(compact,window.scrollY,desktopQuery().matches);
 // Avoid removing a currently focused control from the keyboard tab order.
 const focused=document.activeElement?.closest?.('.tab-bar,#data-status,#live-status,.rd-status-toggle');
 const value=next&&!focused;
 if(value===compact)return;compact=value;root.classList.toggle('rd-header-compact',compact);
}
function installHeader(){
 if(headerReady)return;headerReady=true;
 const actions=document.querySelector('.app-header .rd-suite-actions');
 if(actions){
  const b=node('button','rd-query-jump','조회 ↑');b.type='button';b.setAttribute('aria-label','상단 조회 조건 및 전체 상태 보기');b.addEventListener('click',()=>{root.classList.remove('rd-header-compact');compact=false;window.scrollTo({top:0,behavior:'auto'});const first=$('date-from');if(first)first.focus({preventScroll:true})});actions.append(b);
 }
 window.addEventListener('scroll',updateCompact,{passive:true});window.addEventListener('resize',schedule,{passive:true});
 document.addEventListener('focusout',()=>window.setTimeout(updateCompact,0));updateCompact();
}
function skeleton(){
 const s=node('div','rd-skeleton');s.setAttribute('aria-hidden','true');s.hidden=true;
 for(let i=0;i<3;i++){const card=node('div','rd-skeleton-card');for(const cls of ['short','value','long'])card.append(node('span','rd-skeleton-line '+cls));s.append(card)}return s;
}
function attachStatus(el){
 let entry=statuses.get(el);
 if(!entry){
  entry={expanded:false};statuses.set(el,entry);
  if(statusIds.has(el.id)){
   const b=node('button','rd-status-toggle');b.type='button';b.hidden=true;b.setAttribute('aria-controls',el.id);const preview=node('span','rd-status-preview'),label=node('span','rd-status-label');b.append(preview,label);el.after(b);entry.button=b;entry.preview=preview;entry.label=label;
   b.addEventListener('click',()=>{entry.expanded=!entry.expanded;syncStatus(el,entry)});
  }
  if(loadIds.has(el.id)&&!(root.dataset.suite==='realdash'&&el.id==='status')){
   const s=skeleton();entry.skeleton=s;
   if(el.id==='status'&&root.dataset.suite==='signal'){const intro=el.closest('.intro');(intro||el).after(s)}
   else el.after(s);
  }
 }
 syncStatus(el,entry);
}
function syncStatus(el,entry){
 const value=el.textContent,loading=isLoading(value)&&!el.hidden;
 if(entry.skeleton&&entry.skeleton.hidden===loading)entry.skeleton.hidden=!loading;
 if(!entry.button)return;
 const warn=el.classList.contains('warn')||el.classList.contains('error')||el.classList.contains('bad')||el.classList.contains('danger');
 const preview=warn||loading||el.hidden?'':statusPreview(value);
 const eligible=!!preview;
 if(entry.button.hidden===eligible)entry.button.hidden=!eligible;
 el.classList.toggle('rd-status-collapsed',eligible&&!entry.expanded);
 const text=entry.expanded?'':preview;
 if(entry.preview.textContent!==text)entry.preview.textContent=text;
 const label=entry.expanded?'접기':'상세 보기';
 if(entry.label.textContent!==label)entry.label.textContent=label;
 entry.button.setAttribute('aria-expanded',String(eligible&&entry.expanded));
}
function installLoader(){
 const l=$('loader');if(l&&!l.querySelector('.rd-skeleton')){const s=skeleton();s.hidden=false;l.append(s)}
}
function setTableMode(entry,mode){
 entry.mode=mode;entry.wrap.dataset.rdMode=mode;
 const cards=mode==='cards'||(mode==='auto'&&mobileQuery().matches);
 entry.wrap.classList.toggle('rd-card-table',cards);
 for(const [button,active] of [[entry.tableBtn,!cards],[entry.cardBtn,cards]]){button.setAttribute('aria-pressed',String(active));button.classList.toggle('is-current',active)}
}
function prepareTable(table){
 const heads=table.tHead?.rows;
 if(!heads||heads.length!==1)return;
 const headers=[...heads[0].cells];
 if(headers.length<2||headers.length>15||headers.some(h=>h.colSpan!==1||h.rowSpan!==1))return;
 let wrap=table.parentElement;
 if(!wrap.matches('.scroll,.table-wrap,.ai-scroll,.map-table-wrap,.mi-scroll,.rd-table-shell')){
  if(!table.classList.contains('rd-table'))return;
  const shell=node('div','rd-table-shell');table.before(shell);shell.append(table);wrap=shell;
 }
 if(wrap.querySelectorAll(':scope > table').length!==1)return;
 const complex=[...table.tBodies].some(b=>[...b.rows].some(r=>[...r.cells].some(c=>c.rowSpan!==1)||(r.cells.length!==headers.length&&!(r.cells.length===1&&r.cells[0].colSpan===headers.length))||([...r.cells].some(c=>c.colSpan!==1)&&r.cells.length!==1)));
 let entry=tables.get(table);
 if(complex){if(entry){entry.cardBtn.disabled=true;setTableMode(entry,'table')}return}
 if(entry)entry.cardBtn.disabled=false;
 if(!entry){
  const controls=node('div','rd-table-tools');controls.setAttribute('role','group');controls.setAttribute('aria-label','데이터 표 보기 형식');
  const tableBtn=node('button','','표'),cardBtn=node('button','','카드');tableBtn.type=cardBtn.type='button';
  if(!table.id)table.id='rd-table-'+(++tableCounter);
  tableBtn.setAttribute('aria-controls',table.id);cardBtn.setAttribute('aria-controls',table.id);
  controls.append(node('span','rd-table-label','보기'),tableBtn,cardBtn);wrap.insertBefore(controls,table);
  entry={wrap,tableBtn,cardBtn,mode:'auto'};tables.set(table,entry);
  tableBtn.addEventListener('click',()=>setTableMode(entry,'table'));
  cardBtn.addEventListener('click',()=>setTableMode(entry,'cards'));
  table.setAttribute('role','table');if(table.tHead)table.tHead.setAttribute('role','rowgroup');
  heads[0].setAttribute('role','row');headers.forEach(h=>h.setAttribute('role','columnheader'));
 }
 wrap.classList.add('rd-table-enhanced');
 const names=headers.map(h=>clean(h.textContent));
 for(const body of table.tBodies){
  body.setAttribute('role','rowgroup');
  for(const row of body.rows){
   row.setAttribute('role','row');const cells=[...row.cells],regular=cells.length===names.length&&cells.every(c=>c.colSpan===1&&c.rowSpan===1);
   row.classList.toggle('rd-card-row',regular);
   if(!regular)continue;
   cells.forEach((cell,i)=>{if(cell.dataset.rdLabel!==names[i])cell.dataset.rdLabel=names[i];cell.setAttribute('role',cell.tagName==='TH'?'rowheader':'cell')});
  }
 }
 setTableMode(entry,entry.mode);
}
function scan(){
 scheduled=false;updateCompact();updateNav();
 for(const id of new Set([...statusIds,...loadIds])){const el=$(id);if(el)attachStatus(el)}
 installLoader();
 for(const t of document.querySelectorAll('main table,.modal-panel table'))prepareTable(t);
}
function schedule(){if(!scheduled){scheduled=true;(window.requestAnimationFrame||window.setTimeout)(scan)}}
function start(){
 if(root.dataset.rdUi==='3.2')return;
 root.dataset.rdUi='3.2';installNav();installHeader();scan();
 window.addEventListener('hashchange',()=>{updateNav();setMore(false)});
 if(typeof MutationObserver==='function'){
  // Observe actual text/content updates, not style or class changes made by this UI.
  const observer=new MutationObserver(records=>{if(records.some(r=>!(r.target.nodeType===1?r.target:r.target.parentElement)?.closest?.('.rd-status-toggle,.rd-skeleton,.rd-table-tools,.rd-mobile-nav')))schedule()});
  const main=document.querySelector('main');if(main)observer.observe(main,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['hidden']});
  const header=document.querySelector('.app-header');if(header)observer.observe(header,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['hidden']});
 }
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();
})();
