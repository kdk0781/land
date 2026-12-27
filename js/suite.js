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
 const result={start,end:current,months:0,expected:0,trade:0,rent:0,unknownTrade:[],unknownRent:[],unknownMonth:[],legacyRent:[]};
 for(let month=start;month<=current;month=nextMonth(month)){
   result.months++;
   const m=entries.get(month),c=m?.coverage;
   if(m?.source!=='molit'||!c||!Number.isInteger(c.expected)||c.expected<=0){
     result.unknownMonth.push(month);result.unknownTrade.push(month);result.unknownRent.push(month);continue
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
 const r=summarize(manifest,202605,current);
 if(!r){host.hidden=true;return}
 const num=v=>v.toLocaleString('ko-KR'),pct=v=>v===null?'미확인':v===100?'100%':(Math.floor(v*100)/100).toFixed(2)+'%';
 function card(label,p,ok,unknown){
  const known=p!==null,complete=p===100;
  return '<div class="rd-audit-card"><small>'+label+'</small><strong class="'+(complete?'is-complete':'is-partial')+'">'+pct(p)+'</strong><div class="rd-audit-bar" aria-hidden="true"><i style="width:'+(known?p:0)+'%"></i></div><p>'+(known?'성공 '+num(ok)+' / '+num(r.expected)+' · 미해결 '+num(r.expected-ok):'수집 범위 미확인 '+unknown.length+'개월')+'</p></div>';
 }
 host.innerHTML=card('매매 지역 수집률',r.tradePct,r.trade,r.unknownTrade)+card('전세 지역 수집률',r.rentPct,r.rent,r.unknownRent)+
 '<p class="rd-audit-meta">'+monthLabel(r.start)+' ~ '+monthLabel(r.end)+' · '+r.months+'개월 · 월·지역별 API 수집 메타데이터 기준. '+(r.legacyRent.length?'이전 형식 전세는 보유 수 및 실패 수 기준. ':'')+(r.unknownMonth.length?'미확인 월 '+r.unknownMonth.map(monthLabel).join(', ')+'. ':'')+'개별 거래의 신고 완전성을 의미하지 않습니다.</p>';
 host.hidden=false;
}
function init(){
 themeSync();activeNav();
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
