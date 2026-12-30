/* RealDash DEAL INTELLIGENCE — descriptive transaction statistics, not appraisal. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.DealInsight=api})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const valid=m=>Number.isInteger(m)&&m>=200001&&m<=209912&&m%100>=1&&m%100<=12;
const idx=m=>Math.floor(m/100)*12+m%100-1;
const shift=(m,n)=>{const i=idx(m)+n;return Math.floor(i/12)*100+i%12+1};
const current=()=>Number(new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit'}).format(new Date()).replace('-',''));
const months=(a,b)=>valid(a)&&valid(b)&&a<=b?Array.from({length:idx(b)-idx(a)+1},(_,i)=>shift(a,i)):[];
function verified(c,a,b,col=2){const ms=months(a,b),meta=new Map((c?.months||[]).map(r=>[r[0],r]));return ms.length>0&&ms.every(m=>meta.get(m)?.[col]===true)}
function q(values,p){if(!values.length)return null;const s=[...values].sort((a,b)=>a-b),i=(s.length-1)*p,l=Math.floor(i);return s[l]+(s[Math.ceil(i)]-s[l])*(i-l)}
const active=(d,area,a,b)=>d.sales.filter(r=>r[2]===area&&r[0]>=a&&r[0]<=b&&r[5]===0&&Number.isFinite(r[3])&&r[3]>0);
const pct=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&b>0?(a/b-1)*100:null;
const day=r=>r[0]*100+r[1];
function analyze(d,area,c,{end=c?.months?.at(-1)?.[0],period=6,floor=null,now=current(),known=true}={}){
 if(!valid(end)||![3,6,12].includes(period)||!Number.isFinite(area)||area<=0)throw Error('분석 조건 오류');
 const last=c.months.at(-1)[0],closed=Math.min(end,last,shift(now,-1)),start=shift(closed,1-period);
 const all=active(d,area,start,closed),selected=floor===null?all:all.filter(r=>r[4]===floor),prices=selected.map(r=>r[3]);
 const verifiedPrice=known&&verified(c,start,closed),ready=verifiedPrice&&prices.length>=5;
 const price={start,end:closed,period,floor,count:prices.length,ready,reason:!known?'지번 미확인 단지':!verifiedPrice?'기간 원본 검증 또는 자료 부족':prices.length<5?'정상 매매 표본 5건 미만':'',low:ready?q(prices,.25):null,mid:ready?q(prices,.5):null,high:ready?q(prices,.75):null};
 // Latest contract-day median, compared to earlier individual trades; no intraday ordering inferred.
 const latestEnd=Math.min(end,last,now),recordStart=shift(latestEnd,-11),rs=active(d,area,recordStart,latestEnd).sort((a,b)=>day(b)-day(a)),latestDay=rs.length?day(rs[0]):null,latest=latestDay?q(rs.filter(r=>day(r)===latestDay).map(r=>r[3]),.5):null,before=rs.filter(r=>day(r)<latestDay).map(r=>r[3]);
 const recordOK=known&&verified(c,recordStart,latestEnd)&&before.length>=5&&latest!=null;
 const priorHigh=before.length?Math.max(...before):null,priorLow=before.length?Math.min(...before):null;
 const records={start:recordStart,end:latestEnd,count:rs.length,priorCount:before.length,latestDay,latest,ready:recordOK,reason:!known?'지번 미확인 단지':!verified(c,recordStart,latestEnd)?'12개월 원본 검증 또는 자료 부족':before.length<5?'비교 거래 5건 미만':'',high:recordOK?Math.max(...rs.map(r=>r[3])):null,low:recordOK?Math.min(...rs.map(r=>r[3])):null,priorHigh:recordOK?priorHigh:null,priorLow:recordOK?priorLow:null,signal:!recordOK?'판단 보류':latest>priorHigh?'최신일 신고가 탐지':latest<priorLow?'최신일 신저가 탐지':'이전 가격 범위 내',provisional:latestEnd>=now};
 const recentStart=shift(closed,-2),priorStart=shift(closed,-5),recent=active(d,area,recentStart,closed),prior=active(d,area,priorStart,shift(closed,-3)),activityOK=known&&verified(c,priorStart,closed),delta=activityOK?pct(recent.length,prior.length):null;
 const dates=active(d,area,c.months[0][0],latestEnd).map(day),lastDay=dates.length?Math.max(...dates):null;
 const activity={start:priorStart,end:closed,ready:activityOK,recent:activityOK?recent.length:null,prior:activityOK?prior.length:null,delta,signal:!activityOK?'검증 대기':!prior.length?(recent.length?'이전 0건 · 증가율 산정 불가':'양 기간 0건'):delta>=10?'거래 증가':delta<=-10?'거래 감소':'거래 유사',lastDay};
 return {area,price,records,activity};
}
function position(price,input){if(!price.ready||!Number.isFinite(input)||input<=0)return null;return {label:input<price.low?'중앙 50% 범위보다 낮음':input>price.high?'중앙 50% 범위보다 높음':'중앙 50% 범위 내',delta:pct(input,price.mid)}}
function closestArea(areas,target){const match=areas.filter(a=>Math.abs(a-target)<=2).sort((a,b)=>Math.abs(a-target)-Math.abs(b-target)||a-b);return match[0]??null}
return {shift,current,months,verified,q,analyze,position,closestArea};
});
