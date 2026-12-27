/* RealDash Market Lab: pure helpers; shared published schema v2. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.RDLab=api})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const monthIndex=ym=>Math.floor(ym/100)*12+ym%100-1;
const indexMonth=i=>Math.floor(i/12)*100+i%12+1;
const monthText=ym=>String(ym).replace(/^(\d{4})(\d{2})$/,'$1-$2');
const validMonth=m=>Number.isInteger(m)&&m>=200001&&m<=209912&&m%100>=1&&m%100<=12;
function range(a,b){if(!validMonth(a)||!validMonth(b)||a>b||monthIndex(b)-monthIndex(a)>11)throw Error('최대 12개월까지 선택하세요.');return Array.from({length:monthIndex(b)-monthIndex(a)+1},(_,i)=>indexMonth(monthIndex(a)+i))}
function quantile(xs,p=.5){const a=xs.filter(Number.isFinite).sort((x,y)=>x-y);if(!a.length)return null;const i=(a.length-1)*p,j=Math.floor(i);return a[j]+(a[Math.ceil(i)]-a[j])*(i-j)}
const median=xs=>quantile(xs);
const cmp=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&b>0?(a/b-1)*100:null;
const key=r=>JSON.stringify([r[0],r[1],r[2],r[3],r[13]||'',Number(r[4].toFixed(2))]);
const watchKey=r=>[r[0],r[1],r[2],r[3]].join('|');
const areaMatches=(x,area)=>!area||area==='all'||(area==='small'?x<60:area==='mid'?x>=60&&x<=85:area==='large'?x>85:Math.abs(x-Number(area))<.005);
const active=(r,unknown)=>r[10]===false||(unknown&&r[10]===null);
function filter(rows,f){const q=(f.q||'').trim().toLocaleLowerCase();return rows.filter(r=>(!f.sido||r[0]===f.sido)&&(!f.gu||r[1]===f.gu)&&(!f.dong||r[2]===f.dong)&&(!q||r[3].toLocaleLowerCase().includes(q))&&areaMatches(r[4],f.exact||f.area)&&(!f.min||r[8]>=f.min)&&(!f.max||r[8]<=f.max)&&(!f.watch||f.watchSet.has(watchKey(r)))&&(!f.broker||!r[11].includes('직거래')))}
function metrics(rows){const p=rows.map(r=>r[8]),ratio=rows.filter(r=>r[9]>0&&r[14]>0).map(r=>r[9]/r[8]*100);return {n:rows.length,median:median(p),q1:quantile(p,.25),q3:quantile(p,.75),min:p.length?p.reduce((a,b)=>Math.min(a,b),Infinity):null,max:p.length?p.reduce((a,b)=>Math.max(a,b),0):null,unit:median(rows.map(r=>r[8]*3.3058/r[4])),ratio:median(ratio),ratioN:ratio.length,unknown:rows.filter(r=>r[10]===null).length}}
function group(rows,fn){const map=new Map();for(const r of rows){const k=fn(r);if(!map.has(k))map.set(k,[]);map.get(k).push(r)}return map}
function units(rows){return [...group(rows,key)].map(([id,list])=>({id,row:list[0],...metrics(list),latest:list.reduce((a,b)=>b[6]*100+b[7]>a[6]*100+a[7]?b:a)}))}
function series(rows,months){const by=group(rows,r=>r[6]);return months.map(ym=>({ym,...metrics(by.get(ym)||[])}))}
function completeness(m){const c=m?.coverage;return !!(m?.source==='molit'&&c?.expected>0&&c.fresh===c.expected&&c.failed===0)}
function rentComplete(m){const c=m?.coverage;return !!(m?.source==='molit'&&c?.expected>0&&(c.rentFresh??c.rentAvailable)===c.expected&&!c.rentFailed)}
function compareMonth(a,b,manifest,loaded,current){return !!(a&&b&&a.ym<current&&b.ym<current&&monthIndex(a.ym)-monthIndex(b.ym)===1&&a.n>=5&&b.n>=5&&loaded.has(a.ym)&&loaded.has(b.ym)&&completeness(manifest.get(a.ym))&&completeness(manifest.get(b.ym)))}
function distribution(rows){const bands=[0,30000,50000,70000,100000,150000,200000,Infinity];const counts=new Array(bands.length-1).fill(0);for(const r of rows){const i=bands.findIndex((b,i)=>i>0&&r[8]<b);if(i>0)counts[i-1]++}return counts}
function validateManifest(m){if(m?.schema!==2||!Array.isArray(m.months)||!m.months.length)throw Error('월별 목록 형식 오류');const ids=new Set();for(const x of m.months){if(!validMonth(x.month)||ids.has(x.month)||x.file!=='data/'+x.month+'.json'||!Number.isInteger(x.count)||x.count<0||!['legacy','molit'].includes(x.source))throw Error('월별 목록 데이터 오류');ids.add(x.month)}return {...m,months:[...m.months].sort((a,b)=>a.month-b.month)}}
function validateRows(o,m){if(o?.schema!==2||o.month!==m.month||o.source!==m.source||!Array.isArray(o.rows)||o.rows.length!==m.count)throw Error('월 파일 검증 실패');for(const r of o.rows){if(!Array.isArray(r)||r.length!==15||r[6]!==m.month||![0,1,2,3,11,12,13].every(i=>typeof r[i]==='string')||![4,5,6,7,8,9,14].every(i=>Number.isFinite(r[i]))||r[4]<=0||r[8]<=0||r[9]<0||r[14]<0||!Number.isInteger(r[7])||r[7]<1||r[7]>new Date(Date.UTC(Math.floor(m.month/100),m.month%100,0)).getUTCDate()||![true,false,null].includes(r[10]))throw Error('거래 행 형식 오류')}return o.rows}
function csvCell(v){let s=String(v??'');if(typeof v!=='number'&&/^\s*[=+@\-\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'}
return {range,monthIndex,indexMonth,monthText,validMonth,quantile,median,cmp,key,watchKey,areaMatches,active,filter,metrics,group,units,series,completeness,rentComplete,compareMonth,distribution,validateManifest,validateRows,csvCell};
});
