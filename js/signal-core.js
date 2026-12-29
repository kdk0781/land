/* LAND SIGNAL v1 — pure analysis functions; no network or DOM */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.LandSignal=api})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const DAY=86400000;
function day(n){const s=String(n);return Date.UTC(+s.slice(0,4),+s.slice(4,6)-1,+s.slice(6,8))}
function numberDate(t){return +new Date(t).toISOString().slice(0,10).replaceAll('-','')}
function todayKST(now=Date.now()){return +new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(now)).replaceAll('-','')}
const shift=(n,d)=>numberDate(day(n)+d*DAY);
const ym=n=>Math.floor(n/100);
function months(a,b){const out=[];let y=Math.floor(a/100),m=a%100;while(y*100+m<=b){out.push(y*100+m);if(++m===13){y++;m=1}}return out}
const dateLabel=n=>String(n).replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3');
const monthLabel=n=>String(n).replace(/^(\d{4})(\d{2})$/,'$1-$2');
const num=n=>Number.isFinite(n)?n:null;
function checkManifest(m){if(m?.schema!==2||!Array.isArray(m.months)||!m.months.length)throw Error('manifest.json 형식 오류');let seen=new Set();for(const x of m.months){if(!Number.isInteger(x.month)||x.month<200001||x.month>209912||x.month%100<1||x.month%100>12||seen.has(x.month)||x.file!=='data/'+x.month+'.json'||!Number.isInteger(x.count)||x.count<0)throw Error('월 목록 형식 오류');seen.add(x.month)}return {...m,months:[...m.months].sort((a,b)=>a.month-b.month)}}
// Completeness, integrity and refresh age are independent signals.
const bounded=(n,max)=>Number.isInteger(n)&&n>=0&&n<=max;
function monthFreshness(m,now=Date.now(),current=ym(todayKST(now))){
 if(!m||m.month!==current)return [];
 return ['trade','rent'].map(service=>{
  const meta=m.freshness?.[service],label=service==='trade'?'매매':'전세';
  const time=meta?.latest??(service==='trade'?m.fetchedAt:null);
  const oldest=meta?.oldest??time,t=Date.parse(oldest),last=Date.parse(time);
  const exact=meta&&meta.known===m.coverage?.expected;
  const limit=(service==='trade'?3:30)*3600000;
  const state=!Number.isFinite(t)||!Number.isFinite(last)?'unknown':last>now+300000||t>last?'future':now-t>limit?'stale':!exact?'unknown':'fresh';
  return {service,label,time,oldest,known:meta?.known??null,state,reason:label+({fresh:' 갱신 정상',stale:' 갱신 권장',unknown:' 전국 갱신시각 미확인',future:' 수집시각 오류'})[state]};
 });
}
function monthHealth(m,now=Date.now(),current=ym(todayKST(now))){
 if(!m)return {state:'error',reasons:['월 데이터 없음'],freshness:[]};
 const reasons=[];let state='ok';const warn=x=>{reasons.push(x);if(state==='ok')state='warn'};const err=x=>{reasons.push(x);state='error'};
 if(m.source!=='molit')warn('기존 자료 · 전국 수집 범위/해제 확인 불가');
 const c=m.coverage,n=c?.expected;
 if(!Number.isInteger(n)||n<=0)warn('지역 수집 범위 미확인');
 else for(const [label,avail,fresh,failed,pending] of [['매매','available','fresh','failed','pendingTrade'],['전세','rentAvailable','rentFresh','rentFailed','pendingRent']]){
  if(![c[avail],c[fresh],c[failed]].every(v=>bounded(v,n))){warn(label+' 수집 기록 미확인');continue}
  if(c[fresh]>c[avail]||c[fresh]+c[failed]!==n||(c[pending]!=null&&(!Array.isArray(c[pending])||new Set(c[pending]).size!==c[failed]||c[pending].length!==c[failed])))err(label+' 수집 집계 불일치');
  else if(c[avail]<n&&label==='매매')err(label+' 지역 보유 부족');
  else if(c[avail]<n||c[fresh]<n||c[failed]>0)warn(label+' 수집 일부 실패/미확인');
 }
 const i=m.integrity;
 if(!i)warn('API 원본 검증 기록 없음');
 else if(!Number.isInteger(i.expected)||i.expected<=0||!bounded(i.tradeVerified,i.expected)||!bounded(i.rentVerified,i.expected)||(m.source==='molit'&&c&&i.expected!==n))err('월별 검증 집계 불일치');
 else {
  const full=i.tradeVerified===i.expected&&i.rentVerified===i.expected;
  if((i.state==='verified')!==full||['Trade','Rent'].some(k=>i['pending'+k]!=null&&(!Array.isArray(i['pending'+k])||i['pending'+k].length!==i.expected-i[k.toLowerCase()+'Verified']||new Set(i['pending'+k]).size!==i['pending'+k].length)))err('월별 검증 상태 불일치');
  else if(!full)warn('API 원본 대조 대기');
  if(full&&((i.zeroTradeProvinces?.length??0)||(i.zeroRentProvinces?.length??0)))err('0건 의심 지역과 검증 결과 불일치');
 }
 if(!m.count)err('거래 행 없음 (수집 성공 여부 확인)');
 return {state,reasons:reasons.length?reasons:['매매·전세 수집 및 원본 대조 완료'],freshness:monthFreshness(m,now,current)};
}
function guardConsistency(manifest){
 const a=manifest.integrity;if(!a)return ['전체 검증 집계 없음'];
 const valid=n=>Number.isInteger(n)&&n>=200001&&n<=209912&&n%100>=1&&n%100<=12;
 if(!valid(a.scopeStart)||!valid(a.scopeEnd)||a.scopeEnd<a.scopeStart)return ['검증 기간 오류'];
 const range=months(a.scopeStart,a.scopeEnd),by=new Map(manifest.months.map(m=>[m.month,m]));
 let tradeVerified=0,rentVerified=0,publishedTrade=0,publishedRent=0,expected=0,unknown=0;
 for(const month of range){const m=by.get(month),i=m?.integrity,c=m?.coverage;if(i){expected+=i.expected;tradeVerified+=i.tradeVerified;rentVerified+=i.rentVerified}else unknown++;
  if(m?.source==='molit'&&c){publishedTrade+=c.fresh??0;publishedRent+=c.rentFresh??c.rentAvailable??0}}
 const issues=[];
 if(!Number.isInteger(a.expected)||a.expected<=0||range.length!==a.months||(!unknown&&expected!==a.expected)||expected>a.expected)issues.push('전체 검증 대상 수 불일치');
 for(const [key,value] of Object.entries({tradeVerified,rentVerified,publishedTrade,publishedRent})){if(!bounded(a[key],a.expected)||a[key]!==value)issues.push('전체 '+({tradeVerified:'매매 검증',rentVerified:'전세 검증',publishedTrade:'매매 수집',publishedRent:'전세 수집'})[key]+' 집계 불일치')}
 const full=a.tradeVerified===a.expected&&a.rentVerified===a.expected;
 if((a.state==='verified')!==full||full&&(unknown||publishedTrade!==a.expected||publishedRent!==a.expected))issues.push('전체 검증 상태 불일치');
 return issues;
}
function validateRows(obj,m){if(obj?.schema!==2||obj.month!==m.month||obj.source!==m.source||!Array.isArray(obj.rows)||obj.rows.length!==m.count)throw Error('월/출처/행 수 불일치');if(obj.firstSeen!=null&&(!Array.isArray(obj.firstSeen)||obj.firstSeen.length!==obj.rows.length))throw Error('최초 확인일 배열 불일치');for(const r of obj.rows){if(!Array.isArray(r)||r.length!==15||r[6]!==m.month||![0,1,2,3,11,12,13].every(i=>typeof r[i]==='string')||![4,5,6,7,8,9,14].every(i=>Number.isFinite(r[i]))||r[4]<=0||r[8]<=0||r[9]<0||r[14]<0||!Number.isInteger(r[7])||![null,true,false].includes(r[10])||numberDate(day(r[6]*100+r[7]))!==r[6]*100+r[7])throw Error('거래 행 형식 오류')}
 if(obj.districtSlices){let cursor=0;for(const [,v] of Object.entries(obj.districtSlices).sort(([a],[b])=>a.localeCompare(b))){if(v.start!==cursor||!Number.isInteger(v.count)||v.count<0)throw Error('지역별 경계 오류');cursor+=v.count}if(cursor!==obj.rows.length)throw Error('지역별 행 수 불일치')}
 return obj.rows;
}
function complete(m){const c=m?.coverage;return !!(m?.source==='molit'&&c?.expected>0&&c.available===c.expected&&c.fresh===c.expected&&c.failed===0&&(!m.integrity||m.integrity.tradeVerified===m.integrity.expected))}
const k=r=>[r[0],r[1],r[2],r[12]||r[3]+'|'+r[13],r[4].toFixed(2)].join('|');
function median(xs){if(!xs.length)return null;const a=[...xs].sort((a,b)=>a-b),i=Math.floor(a.length/2);return a.length%2?a[i]:(a[i-1]+a[i])/2}
function analyse(rows,end,{sido='',gu='',apt='',watch=[],onlyWatch=false,canCompare=true,canHistory=true}={}){
 const start=shift(end,-6),previous=shift(end,-7),prevStart=shift(end,-13),histStart=shift(start,-90);
 const filtered=rows.filter(r=>(!sido||r[0]===sido)&&(!gu||r[1]===gu)&&(!apt||r[3].toLowerCase().includes(apt.toLowerCase()))&&(!onlyWatch||watch.includes([r[0],r[1],r[2],r[3]].join('|'))));
 const dt=r=>r[6]*100+r[7];const eligible=r=>r[10]===false&&!r[11].includes('직거래');
 const current=filtered.filter(r=>dt(r)>=start&&dt(r)<=end),prev=filtered.filter(r=>dt(r)>=prevStart&&dt(r)<=previous);
 const active=current.filter(r=>r[10]===false),before=prev.filter(r=>r[10]===false),unknown=current.filter(r=>r[10]===null).length,cancelled=current.filter(r=>r[10]===true).length;
 const groups=new Map();for(const r of filtered){if(!eligible(r)||dt(r)<histStart||dt(r)>end)continue;const key=k(r);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(r)}
 const highs=[],lows=[];for(const list of groups.values()){list.sort((a,b)=>dt(a)-dt(b));let min=Infinity,max=-Infinity,count=0;
 for(let i=0;i<list.length;){let j=i,d=dt(list[i]);while(j<list.length&&dt(list[j])===d)j++;for(let q=i;q<j;q++){const r=list[q];if(canHistory&&d>=start&&count>=3){if(r[8]>max)highs.push({r,prior:max,pct:(r[8]/max-1)*100});if(r[8]<min)lows.push({r,prior:min,pct:(r[8]/min-1)*100})}}for(let q=i;q<j;q++){min=Math.min(min,list[q][8]);max=Math.max(max,list[q][8]);count++}i=j}}
 const regions=new Map();for(const [set,field] of [[active,'current'],[before,'previous']])for(const r of set){const key=r[0]+' '+r[1];let v=regions.get(key)||{region:key,current:0,previous:0};v[field]++;regions.set(key,v)}
 const change=(a,b)=>canCompare&&a>=5&&b>=5?(a-b)/b*100:null;
 const rs=[...regions.values()].map(x=>({...x,change:change(x.current,x.previous)})).sort((a,b)=>b.current-a.current);
 const ratios=active.filter(r=>r[9]>0&&r[14]>0).map(r=>r[9]/r[8]*100);
 return {start,end,prevStart,previous,histStart,count:active.length,previousCount:before.length,unknown,cancelled,change:change(active.length,before.length),median:median(active.map(r=>r[8])),ratio:median(ratios),ratioN:ratios.length,highs:highs.sort((a,b)=>b.pct-a.pct),lows:lows.sort((a,b)=>a.pct-b.pct),regions:rs,canCompare,canHistory};
}
return {day,numberDate,todayKST,shift,ym,months,dateLabel,monthLabel,checkManifest,monthHealth,monthFreshness,guardConsistency,validateRows,complete,analyse,num}
});
