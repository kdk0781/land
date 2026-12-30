/* Regional signals derived from audited, sanitized APT detail files. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.MarketIntel=api})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const bands=['all','small','mid','large'],num=x=>typeof x==='number'&&Number.isFinite(x)&&x>0,integer=x=>Number.isInteger(x)&&x>=0;
const index=ym=>Math.floor(ym/100)*12+ym%100-1,month=i=>Math.floor(i/12)*100+i%12+1,shift=(ym,n)=>month(index(ym)+n),fmtMonth=ym=>String(ym).replace(/^(\d{4})(\d{2})$/,'$1-$2');
const valid=ym=>Number.isInteger(ym)&&ym>=200001&&ym<=209912&&ym%100>=1&&ym%100<=12;
const current=()=>Number(new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit'}).format(new Date()).replace('-',''));
const key=(s,g)=>JSON.stringify([s,g]),name=r=>r[1]?r[0]+' '+r[1]:r[0]||'전국';
const assert=(v,msg)=>{if(!v)throw Error(msg)};
function prepare(p,m){
 assert(p?.schema===1&&Array.isArray(p.bands)&&p.bands.join(',')===bands.join(',')&&Array.isArray(p.months)&&p.months.length&&Array.isArray(p.regions)&&m?.schema===2&&Array.isArray(m.months),'시장 자료 형식 오류');
 const source=[...m.months].sort((a,b)=>a.month-b.month).map(x=>{
  const c=x.coverage||{},i=x.integrity||{},n=c.expected,verified=i.expected;
  return [x.month,x.source,!!(n&&c.fresh===n&&!c.failed&&verified===n&&i.tradeVerified===n),!!(n&&c.rentFresh===n&&!c.rentFailed&&verified===n&&i.rentVerified===n),x.hash]});
 assert(JSON.stringify(source)===JSON.stringify(p.months)&&p.months.every(x=>valid(x[0])),'시장 자료와 공개 manifest 계약월·검증 상태 불일치');
 const map=new Map(),ys=p.months.map(x=>x[0]),meta=new Map(p.months.map(x=>[x[0],x]));
 for(const r of p.regions){
  assert(Array.isArray(r)&&r.length===3&&typeof r[0]==='string'&&typeof r[1]==='string'&&(r[0]||!r[1])&&Array.isArray(r[2])&&r[2].length===ys.length&&!map.has(key(r[0],r[1])),'시장 지역 형식 오류');
  r[2].forEach((v,j)=>{assert(Array.isArray(v)&&v.length===6&&v[0]===ys[j]&&(v[1]===null||typeof v[1]==='string'),'월별 시장 형식 오류');for(const a of v.slice(2))assert(Array.isArray(a)&&a.length===4&&integer(a[0])&&integer(a[2])&&(a[0]?num(a[1]):a[1]===null)&&(a[2]?num(a[3]):a[3]===null),'시장 표본 오류');for(const i of [0,2])assert(v[2][i]===v.slice(3).reduce((s,a)=>s+a[i],0),'시장 면적 합계 오류')});
  map.set(key(r[0],r[1]),{sido:r[0],gu:r[1],label:name(r),rows:new Map(r[2].map(x=>[x[0],x]))});
 }
 assert(map.has(key('','')),'전국 자료 없음');
 return {map,ys,meta};
}
function windowMonths(end,n){return Array.from({length:n},(_,i)=>shift(end,i-n+1))}
function closedEnd(data,now=current()){return Math.min(shift(now,-1),data.ys.at(-1))}
function sample(data,r,ym,area){
 const v=r.rows.get(ym),m=data.meta.get(ym),a=v?.[2+bands.indexOf(area)];return {ym,signature:v?.[1]||null,tradeOK:!!(v?.[1]&&m?.[2]),rentOK:!!(v?.[1]&&m?.[3]),n:a?.[0]??null,price:a?.[1]??null,rentN:a?.[2]??null,rent:a?.[3]??null};
}
function pct(a,b){return num(a)&&num(b)?(a/b-1)*100:null}
function period(rows,type){
 const trade=type==='trade',n=trade?'n':'rentN',p=trade?'price':'rent',ok=trade?'tradeOK':'rentOK';
 if(rows.some(x=>!x[ok]))return {ok:false,reason:'미수집·검증 대기 또는 지역 범위 변경'};
 if(rows.some(x=>x[n]<5||!num(x[p])))return {ok:false,reason:'월별 표본 5건 미만'};
 const count=rows.reduce((s,x)=>s+x[n],0),value=trade?rows.reduce((s,x)=>s+x[p],0)/rows.length:rows.reduce((s,x)=>s+x[p]*x[n],0)/count;
 return {ok:true,count,value};
}
function compare(data,r,end,n,area){
 assert([1,3,6,12].includes(n)&&bands.includes(area)&&valid(end),'조회 조건 오류');
 const recent=windowMonths(end,n).map(ym=>sample(data,r,ym,area)),prior=windowMonths(shift(end,-n),n).map(ym=>sample(data,r,ym,area)),all=prior.concat(recent);
 function side(type){
  const a=period(recent,type),b=period(prior,type);
  if(new Set(all.map(x=>x.signature)).size!==1||!all[0].signature)return {ok:false,reason:'지역 범위가 달라 비교 제한',a,b,price:null,volume:null};
  if(!a.ok||!b.ok)return {ok:false,reason:!a.ok?a.reason:b.reason,a,b,price:null,volume:null};
  return {ok:true,a,b,price:pct(a.value,b.value),volume:pct(a.count,b.count)};
 }
 const trade=side('trade'),rent=side('rent');
 const direction=!trade.ok?'대기':trade.price>=2?'상승':trade.price<=-2?'하락':'보합';
 const activity=!trade.ok?'대기':trade.volume>=10?'거래 증가':trade.volume<=-10?'거래 감소':'거래 유사';
 return {r,end,n,area,recent,prior,trade,rent,direction,activity};
}
function csv(v){let s=String(v??'');if(typeof v!=='number'&&/^\s*[=+@\-\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'}
return {bands,key,name,current,shift,fmtMonth,prepare,closedEnd,windowMonths,sample,compare,csv};
});
