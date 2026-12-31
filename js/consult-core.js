/* SMART CONSULT: deterministic read-only analysis; amounts in 만원, areas in ㎡. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.SmartConsult=api})(globalThis,function(){
'use strict';
const validMonth=m=>Number.isInteger(m)&&m>=200001&&m<=209912&&m%100>=1&&m%100<=12;
const validId=id=>typeof id==='string'&&/^[a-f0-9]{24}$/.test(id);
const validArea=a=>typeof a==='number'&&Number.isFinite(a)&&a>0&&a<10000;
const clamp=(n,lo=0,hi=100)=>Math.min(hi,Math.max(lo,n));
const range=(a,b)=>{if(!validMonth(a)||!validMonth(b)||a>b)throw Error('계약월 범위를 확인하세요.');const r=[];for(let m=a;m<=b;m=m%100===12?(Math.floor(m/100)+1)*100+1:m+1)r.push(m);return r};
function quantile(v,p){if(!v.length)return null;const s=[...v].sort((a,b)=>a-b),i=(s.length-1)*p,l=Math.floor(i);return s[l]+(s[Math.min(l+1,s.length-1)]-s[l])*(i-l)}
function analyze(detail,area,from,to,months,known,candidate=null){
 if(!validArea(area)||!Array.isArray(detail?.sales)||!Array.isArray(detail?.rents))throw Error('단지 또는 면적 자료가 올바르지 않습니다.');
 const scope=range(from,to),by=new Map(months.map(m=>[m[0],m]));
 const saleComplete=scope.every(m=>by.get(m)?.[1]==='molit'&&by.get(m)?.[2]===true),rentComplete=scope.every(m=>by.get(m)?.[1]==='molit'&&by.get(m)?.[3]===true);
 const sales=detail.sales.filter(r=>r[2]===area&&r[0]>=from&&r[0]<=to),normal=sales.filter(r=>r[5]===0&&r[6]==='중개거래'&&Number.isFinite(r[3])&&r[3]>0);
 const excluded=sales.length-normal.length,values=normal.map(r=>r[3]),n=values.length,median=quantile(values,.5),low=quantile(values,.25),high=quantile(values,.75);
 const eligible=!!known&&saleComplete&&n>=5; const confidence=!eligible?'판단 보류':n>=20?'표본 충분':n>=10?'표본 보통':'표본 적음';
 const timeline=scope.map(m=>{const s=normal.filter(r=>r[0]===m),rs=detail.rents.filter(r=>r[0]===m&&r[1]===area&&r[2]>0&&r[3]>0),cnt=rs.reduce((a,r)=>a+r[3],0),mean=cnt?rs.reduce((a,r)=>a+r[2]*r[3],0)/cnt:null,med=quantile(s.map(r=>r[3]),.5);return {month:m,sales:s.length,median:med,rents:cnt,rentMean:mean,ratio:med!=null&&mean!=null?100*mean/med:null}});
 const pair=[...timeline].reverse().find(m=>m.sales>=3&&m.rents>=3&&m.ratio!==null),risk=known&&saleComplete&&rentComplete&&pair?{month:pair.month,ratio:pair.ratio,gap:pair.median-pair.rentMean,sales:pair.sales,rents:pair.rents,level:pair.ratio>=100?'매매 기준 초과':pair.ratio>=80?'높은 전세가율 구간':pair.ratio>=60?'중간 전세가율 구간':'낮은 전세가율 구간'}:null;
 const input=typeof candidate==='number'&&Number.isFinite(candidate)&&candidate>0?candidate:null;
 const delta=eligible&&input!=null?(input/median-1)*100:null;
 const monthsActive=timeline.filter(m=>m.sales>0).length;
 const components=eligible?[{name:'거래 활동',score:Math.round(clamp(n/scope.length/5*100)),weight:30,description:'월평균 중개거래 5건을 100점으로 환산'},{name:'가격 분포 안정성',score:Math.round(clamp(100-(high-low)/median*200)),weight:30,description:'가격 사분위 범위가 좁을수록 높은 점수'},{name:'거래 지속성',score:Math.round(monthsActive/scope.length*100),weight:20,description:'거래가 확인된 월의 비율'},{name:'검토 가격 적합',score:input===null?null:Math.round(clamp(100-Math.max(0,(input/median-1)*500))),weight:20,description:'검토 가격이 중위가를 초과하는 정도'}]:[];
 const included=components.filter(c=>c.score!==null),weight=included.reduce((a,c)=>a+c.weight,0);
 const score=weight?Math.round(included.reduce((a,c)=>a+c.score*c.weight,0)/weight):null;
 return {area,from,to,n,excluded,median,low,high,eligible,confidence,saleComplete,rentComplete,known:!!known,delta,monthsActive,components,score,weight,risk,timeline,reference:eligible?{low,high,median}:null};
}
function purchase(x){
 const keys=['price','cash','loan','tax','broker','other','interest','years'];for(const k of keys)if(typeof x[k]!=='number'||!Number.isFinite(x[k])||x[k]<0)throw Error('모든 비용·자금 입력값을 확인하세요. 해당하지 않으면 0을 입력하세요.');
 if(x.price<=0||x.price>1e8||x.loan>x.price||x.interest>100||x.years>50||!Number.isInteger(x.years)||x.loan>0&&x.years<1)throw Error('가격, 대출금, 이율, 기간을 확인하세요.');
 const fees=x.tax+x.broker+x.other,total=x.price+fees,required=total-x.loan,gap=Math.max(0,required-x.cash),n=x.years*12,r=x.interest/1200;
 const monthly=x.loan===0?0:r===0?x.loan/n:x.loan*r/(-Math.expm1(-n*Math.log1p(r)));
 if(![fees,total,required,gap,monthly].every(Number.isFinite))throw Error('계산 가능한 범위를 초과했습니다.');
 return {fees,total,required,gap,monthly,interestTotal:Math.max(0,monthly*n-x.loan)};
}
function publicParams(x){if(!validId(x.id)||!validArea(x.area)||!validMonth(x.from)||!validMonth(x.to)||x.from>x.to)throw Error('공유할 단지·면적·기간이 없습니다.');return new URLSearchParams({id:x.id,area:String(x.area),from:String(x.from),to:String(x.to)}).toString()}
const KEY='realdash-consult-v36';
function cleanCase(x){
 if(!x||!/^c-[a-z0-9-]{8,60}$/.test(x.key)||!validId(x.id)||!validArea(x.area)||!validMonth(x.from)||!validMonth(x.to)||x.from>x.to||!['대기','검토','완료'].includes(x.stage)||!Number.isFinite(x.at))return null;
 // Only pseudonymous case codes and generic categories; no names, telephone, raw notes or cash.
 const budget=typeof x.budget==='number'&&Number.isFinite(x.budget)&&x.budget>=0&&x.budget<=1e8?x.budget:0;
 const purpose=['실거주','전세','투자 검토','기타'].includes(x.purpose)?x.purpose:'기타';
 return {key:x.key,id:x.id,area:x.area,from:x.from,to:x.to,stage:x.stage,at:x.at,budget,purpose};
}
function readCases(store){try{const raw=store.getItem(KEY);if(raw===null)return [];const data=JSON.parse(raw);if(!Array.isArray(data))return [];return data.slice(0,100).map(cleanCase).filter(Boolean)}catch{return []}}
function saveCases(store,list){if(!Array.isArray(list)||list.length>100)throw Error('상담 기록은 최대 100건입니다.');const clean=list.map(cleanCase);if(clean.some(v=>!v))throw Error('상담 기록 형식 오류');store.setItem(KEY,JSON.stringify(clean));return clean}
function csv(rows){return '\ufeff'+rows.map(r=>r.map(v=>'"'+String(v??'').replace(/^[\s]*[=+@\-\t\r\n]/,m=>"'"+m).replaceAll('"','""')+'"').join(',')).join('\r\n')}
return {validMonth,validId,validArea,range,quantile,analyze,purchase,publicParams,KEY,cleanCase,readCases,saveCases,csv};
});
