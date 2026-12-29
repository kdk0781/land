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
