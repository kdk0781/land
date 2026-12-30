/* SMART MATCH v3.5. All monetary values are in 만원. No asking-price feed. */
(function(root,factory){const api=factory(typeof module==='object'&&module.exports?require('./apt-core'):root.AptInsight);if(typeof module==='object'&&module.exports)module.exports=api;else root.SmartMatch=api})(globalThis,function(A){
'use strict';
const periods=[3,6,12],clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v)),key=(e,a)=>e.id+':'+a, group=e=>JSON.stringify([e.sido,e.gu,e.dong]),money=v=>Number.isFinite(v)?(v/10000).toFixed(2)+'억':'—';
const shift=(ym,n)=>{const i=Math.floor(ym/100)*12+ym%100-1+n;return Math.floor(i/12)*100+i%12+1};
function prepare(c,data){
 const entries=A.prepare(c),end=c.months.at(-1)[0],monthMap=new Map(c.months.map(m=>[m[0],m])),windows=periods.map(n=>[n,shift(end,1-n),end,...[2,3].map(j=>Array.from({length:n},(_,i)=>monthMap.get(shift(end,-i))?.[j]===true).every(Boolean))]);
 if(data?.schema!==1||JSON.stringify(data.windows)!==JSON.stringify(windows)||data.entries?.length!==entries.length)throw Error('추천 인덱스 범위 오류');
 const byRegion=new Map(),byId=new Map();
 entries.forEach((e,i)=>{const item=data.entries[i];if(item?.[0]!==e.id||item[1]?.length!==e.areas.length)throw Error('추천 단지 불일치');
  const rows=item[1];for(let j=0;j<rows.length;j++){const r=rows[j];if(r.length!==13||r[0]!==e.areas[j])throw Error('추천 면적 오류');for(let k=0;k<6;k++){const n=r[1+k*2],p=r[2+k*2];if(!Number.isInteger(n)||n<0||!(n===0&&p===null||n>0&&Number.isFinite(p)&&p>0&&windows[Math.floor(k/2)][3+k%2]))throw Error('추천 가격 오류')}}
  const unit={e,rows};byId.set(e.id,unit);if(!byRegion.has(e.sido))byRegion.set(e.sido,[]);byRegion.get(e.sido).push(unit);
 });
 return {entries,byId,byRegion,windows,peerCache:new Map(),snapshot:data.catalogSha+':'+data.manifestSha};
}
function criteria(o){
 const f={sido:String(o.sido||''),gu:String(o.gu||''),q:String(o.q||'').slice(0,100).trim(),type:o.type==='rent'?'rent':'sale',budget:Number(o.budget),minBudget:Number(o.minBudget||0),area:Number(o.area),tol:Number(o.tol),period:Number(o.period),min:Number(o.min),near:!!o.near,valueOnly:!!o.valueOnly};
 if(!Number.isFinite(f.budget)||f.budget<=0||f.budget>1e9||!Number.isFinite(f.minBudget)||f.minBudget<0||f.minBudget>f.budget||!Number.isFinite(f.area)||f.area<10||f.area>500||![2,5,10].includes(f.tol)||!periods.includes(f.period)||![1,3,5,10].includes(f.min))throw Error('예산·면적·기간·최소 거래 조건을 확인하세요.');
 if(!f.sido){f.gu='';f.near=false}if(!f.gu)f.near=false;
 return f;
}
const stat=(r,p,t)=>{const i=1+periods.indexOf(p)*4+(t==='rent'?2:0);return {n:r[i],price:r[i+1]}};
function peerGroups(db,p,t){
 const k=p+':'+t;if(db.peerCache.has(k))return db.peerCache.get(k);const map=new Map();
 for(const {e,rows} of db.byId.values()){if(!e.address)continue;const g=group(e);for(const r of rows){const a=stat(r,p,t);if(a.n<3)continue;if(!map.has(g))map.set(g,[]);map.get(g).push({id:e.id,area:r[0],n:a.n,price:a.price})}}
 db.peerCache.set(k,map);return map;
}
function benchmark(groups,e,area,price){
 const best=new Map();
 for(const r of groups.get(group(e))||[]){if(r.id===e.id||Math.abs(r.area-area)>2.000001)continue;const old=best.get(r.id);if(!old||Math.abs(r.area-area)<Math.abs(old.area-area)||Math.abs(r.area-area)===Math.abs(old.area-area)&&r.n>old.n)best.set(r.id,r)}
 if(best.size<3)return {peers:best.size,delta:null,reference:null};
 const reference=A.median([...best.values()].map(r=>r.price/r.area))*area;
 return {peers:best.size,reference,delta:(price/reference-1)*100};
}
function search(db,input){
 const f=criteria(input),w=db.windows[periods.indexOf(f.period)],valid=w[f.type==='rent'?4:3];if(!valid)return {ready:false,reason:'선택 기간 전국 원본 검증 대기',rows:[],window:w};
 const pool=f.sido?(db.byRegion.get(f.sido)||[]):[...db.byId.values()],tokens=f.q.split(/\s+/).filter(Boolean).map(A.normalize),groups=peerGroups(db,f.period,f.type),rows=[];
 let eligible=0,missing=0,over=0,near=0;
 for(const {e,rows:areas} of pool){
  if(f.gu&&e.gu!==f.gu&&!f.near||!tokens.every(t=>e.search.includes(t)))continue;
  const candidates=areas.filter(r=>Math.abs(r[0]-f.area)<=f.tol+1e-7);if(!candidates.length)continue;eligible++;if(!e.address){missing++;continue}
  const hits=[];for(const r of candidates){
   const a=stat(r,f.period,f.type);if(a.n<f.min||!Number.isFinite(a.price))continue;
   if(a.price>f.budget*1.05||a.price<f.minBudget)continue;
   const b=benchmark(groups,e,r[0],a.price),inBudget=a.price<=f.budget,other=f.gu&&f.gu!==e.gu;
   const scores={budget:inBudget?35:0,area:Math.round(25*(1-Math.abs(r[0]-f.area)/(f.tol*2))),region:other?5:15,activity:Math.min(15,Math.round(15*a.n/10)),value:b.delta===null?5:Math.round(clamp(5-b.delta/2,0,10))};
   if(f.valueOnly&&!(b.delta!==null&&b.delta<=-5&&a.n>=3))continue;
   hits.push({e,area:r[0],price:a.price,count:a.n,inBudget,other:!!other,score:Object.values(scores).reduce((a,b)=>a+b,0),scores,...b,key:key(e,r[0])});
  }
  if(!hits.length)continue;
  hits.sort((a,b)=>Number(b.inBudget)-Number(a.inBudget)||b.score-a.score||Math.abs(a.area-f.area)-Math.abs(b.area-f.area)||b.count-a.count||a.price-b.price);
  const h=hits[0];rows.push(h);if(!h.inBudget)over++;if(h.other)near++;
 }
 rows.sort((a,b)=>Number(b.inBudget)-Number(a.inBudget)||Number(a.other)-Number(b.other)||b.score-a.score||b.count-a.count||a.price-b.price||a.key.localeCompare(b.key));
 return {ready:true,rows,window:w,eligible,missing,over,near,within:rows.length-over};
}
// Compare matched unit-area identities, not price changes or preexisting results.
function evaluate(rule,result,snapshot,at=new Date().toISOString()){
 if(!result.ready||rule.snapshot===snapshot)return {rule,events:[],pending:!result.ready};
 const current=result.rows.filter(r=>r.inBudget).map(r=>r.key).sort();if(current.length>5000)return {rule,events:[],pending:true};const old=new Set(rule.keys||[]),baseline=Array.isArray(rule.keys),events=baseline?result.rows.filter(r=>r.inBudget&&!old.has(r.key)).map(r=>({key:rule.id+'|'+snapshot+'|'+r.key,rule:rule.name,name:r.e.name,area:r.area,price:r.price,id:r.e.id,at})):[];return {rule:{...rule,keys:current,snapshot,checked:at},events};
}
const csvCell=x=>{let s=String(x??'');if(/^[=+\-@\t\r\n]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"'};
const csv=rows=>'\ufeff'+rows.map(r=>r.map(csvCell).join(',')).join('\r\n');
return {prepare,criteria,search,evaluate,money,csv,shift,periods};
});
