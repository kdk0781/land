(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.AptInsight=api})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const normalize=x=>String(x??'').normalize('NFKC').toLocaleLowerCase('ko-KR').replace(/\s+/g,'');
const bucket=id=>Math.floor(parseInt(id.slice(0,3),16)/4).toString(16).padStart(3,'0');
const monthText=m=>String(m).slice(0,4)+'-'+String(m).slice(4);
const monthIndex=m=>Math.floor(m/100)*12+m%100-1;
const monthRange=(a,b)=>Array.from({length:monthIndex(b)-monthIndex(a)+1},(_,i)=>{const n=monthIndex(a)+i;return Math.floor(n/12)*100+n%12+1});
function prepare(c){
 if(c?.schema!==1||!Array.isArray(c.entries)||!Array.isArray(c.months)||!c.months.length||c.total!==c.entries.length||!c.buckets)throw Error('단지 목록 형식 오류');
 const ids=new Set();
 return c.entries.map(r=>{if(!Array.isArray(r)||r.length!==9||!(/^[a-f0-9]{24}$/).test(r[0])||ids.has(r[0])||!Array.isArray(r[8])||!/^detail-[a-f0-9]{3}-[a-f0-9]{16}\.json$/.test(c.buckets[bucket(r[0])]||''))throw Error('단지 인덱스 오류');ids.add(r[0]);const [id,sido,gu,dong,name,address,sales,rents,areas]=r;return {id,sido,gu,dong,name,address,sales,rents,areas,search:normalize([sido,gu,dong,name,address].join(' ')),nameKey:normalize(name)}})
}
function search(entries,q,sido='',gu='',limit=50){
 const tokens=String(q||'').trim().split(/\s+/).filter(Boolean).map(normalize),name=normalize(q);
 const hits=entries.filter(r=>(!sido||r.sido===sido)&&(!gu||r.gu===gu)&&tokens.every(t=>r.search.includes(t)));
 hits.sort((a,b)=>Number(b.nameKey===name)-Number(a.nameKey===name)||Number(b.nameKey.startsWith(name))-Number(a.nameKey.startsWith(name))||b.sales+b.rents-a.sales-a.rents||a.name.localeCompare(b.name,'ko'));
 return {total:hits.length,entries:hits.slice(0,limit)}
}
function median(a){if(!a.length)return null;const s=[...a].sort((a,b)=>a-b),i=Math.floor(s.length/2);return s.length%2?s[i]:(s[i-1]+s[i])/2}
const percent=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&b>0?(a/b-1)*100:null;
function metrics(detail,area,start,end,includeUnknown=false){
 const sales=detail.sales.filter(r=>r[2]===area&&r[0]>=start&&r[0]<=end);
 const active=sales.filter(r=>r[5]===0||(includeUnknown&&r[5]===2)).sort((a,b)=>b[0]-a[0]||b[1]-a[1]||b[3]-a[3]);
 const rents=detail.rents.filter(r=>r[1]===area&&r[0]>=start&&r[0]<=end);
 const summarizeRent=rs=>{const n=rs.reduce((s,r)=>s+r[3],0);return {count:n,mean:n?rs.reduce((s,r)=>s+r[2]*r[3],0)/n:null}};
 const timeline=monthRange(start,end).map(ym=>{const t=active.filter(r=>r[0]===ym),rent=summarizeRent(rents.filter(r=>r[0]===ym));const sale=median(t.map(r=>r[3]));return {ym,sale,tradeCount:t.length,rent:rent.mean,rentCount:rent.count,ratio:sale&&rent.mean!=null?rent.mean/sale*100:null,gap:sale&&rent.mean!=null?sale-rent.mean:null}});
 const last=active[0],latest=last?median(active.filter(r=>r[0]===last[0]&&r[1]===last[1]).map(r=>r[3])):null;
 const prices=active.map(r=>r[3]),max=prices.length?prices.reduce((a,b)=>Math.max(a,b),0):null,min=prices.length?prices.reduce((a,b)=>Math.min(a,b),Infinity):null;
 const recentRent=timeline.findLast(x=>x.rentCount>0),paired=timeline.findLast(x=>x.ratio!==null);
 const floorGroups=new Map();for(const r of active){const k=r[4];if(!floorGroups.has(k))floorGroups.set(k,[]);floorGroups.get(k).push(r[3])}
 return {active,sales:sales.sort((a,b)=>b[0]-a[0]||b[1]-a[1]),count:active.length,cancelled:sales.filter(r=>r[5]===1).length,unknown:sales.filter(r=>r[5]===2).length,latest,latestDate:last?last[0]*100+last[1]:null,median:median(prices),max,min,fromPeak:percent(latest,max),fromLow:percent(latest,min),recentRent,paired,timeline,rentTotal:summarizeRent(rents).count,floors:[...floorGroups].sort((a,b)=>a[0]-b[0]).map(([floor,p])=>({floor,count:p.length,median:median(p)}))}
}
function validateDetail(d){if(!d||!Array.isArray(d.sales)||!Array.isArray(d.rents)||d.sales.some(r=>!Array.isArray(r)||r.length!==7||![0,1,2].includes(r[5])||![r[0],r[1],r[2],r[3],r[4]].every(Number.isFinite)||r[2]<=0||r[3]<=0)||d.rents.some(r=>!Array.isArray(r)||r.length!==4||!r.every(Number.isFinite)||r[1]<=0||r[2]<=0||!Number.isInteger(r[3])||r[3]<=0))throw Error('단지 자료 오류');return d}
return {normalize,bucket,monthText,monthRange,prepare,search,median,metrics,validateDetail,percent};
});
