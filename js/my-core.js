(function(root,factory){const api=factory(typeof module==='object'&&module.exports?require('./apt-core'):root.AptInsight);if(typeof module==='object'&&module.exports)module.exports=api;else root.MyInsight=api})(globalThis,function(A){
'use strict';
const KEY='realdash.my-insight.v1',MAX=60,validId=id=>typeof id==='string'&&/^[a-f0-9]{24}$/.test(id),validArea=a=>Number.isFinite(a)&&a>0&&a<10000;
const key=(id,area)=>id+':'+Number(area);
function blank(){return {schema:1,favorites:[],recent:[],alerts:[]}}
function item(x){return x&&validId(x.id)&&validArea(x.area)}
function clean(s){if(s?.schema!==1)return blank();const list=(a,test,n)=>Array.isArray(a)?a.filter(test).slice(0,n):[];
return {schema:1,favorites:list(s.favorites,item,MAX),recent:list(s.recent,item,30),alerts:list(s.alerts,a=>item(a)&&typeof a.message==='string'&&typeof a.at==='string',100)}}
let memory=blank(),storageError=false;
function read(){if(storageError)return memory;try{if(typeof localStorage==='undefined')return memory;const raw=localStorage.getItem(KEY);if(raw!==null)memory=clean(JSON.parse(raw));else if(!storageError)memory=blank()}catch{storageError=true}return memory}
function write(s){memory=clean(s);try{localStorage.setItem(KEY,JSON.stringify(memory));storageError=false}catch{storageError=true}return memory}
function change(fn){const s=read();fn(s);return write(s)}
const has=(id,area)=>read().favorites.some(x=>key(x.id,x.area)===key(id,area));
function toggle(id,area){if(!item({id,area}))return false;return change(s=>{const i=s.favorites.findIndex(x=>key(x.id,x.area)===key(id,area));if(i>=0)s.favorites.splice(i,1);else if(s.favorites.length<MAX)s.favorites.unshift({id,area,threshold:3,addedAt:new Date().toISOString(),baseline:null})}).favorites.some(x=>key(x.id,x.area)===key(id,area))}
function recent(id,area){if(!item({id,area}))return;change(s=>{s.recent=[{id,area,at:new Date().toISOString()},...s.recent.filter(x=>key(x.id,x.area)!==key(id,area))].slice(0,30)})}
function threshold(id,area,value){const n=Number(value);if(!Number.isFinite(n)||n<0.1||n>100)return false;change(s=>{const x=s.favorites.find(x=>key(x.id,x.area)===key(id,area));if(x){x.threshold=n;x.baseline=null;x.checked=null}});return true}
function verified(c,start,end,side=2){const map=new Map(c.months.map(m=>[m[0],m]));return A.monthRange(start,end).every(m=>map.get(m)?.[1]==='molit'&&map.get(m)?.[side]===true)}
function snapshot(d,area,c){const months=c.months.map(m=>m[0]),start=months[0],end=months.at(-1);if(!verified(c,start,end))return null;const m=A.metrics(d,area,start,end,false);return m.latest==null?null:{price:m.latest,date:m.latestDate}}
function evaluateAlert(f,snap){if(!snap)return {status:'자료 부족 또는 검증 대기',baseline:f.baseline||null};const b=f.baseline;if(!b||!Number.isFinite(b.price)||b.price<=0)return {status:'기준가 저장',baseline:snap};const delta=A.percent(snap.price,b.price),limit=Number(f.threshold)||3;
 if(Math.abs(delta)>=limit)return {status:'가격 변화 감지',baseline:snap,delta,previous:b,now:snap};
 return {status:'변동 기준 미달',baseline:b,delta,previous:b,now:snap}}
function applyAlert(id,area,snap){let event=null;change(s=>{const f=s.favorites.find(x=>key(x.id,x.area)===key(id,area));if(!f)return;const r=evaluateAlert(f,snap);f.baseline=r.baseline;f.checked=new Date().toISOString();f.status=r.status;f.last=snap;if(r.status==='가격 변화 감지'){event={id,area,at:f.checked,message:'기준가 대비 '+(r.delta>0?'+':'')+r.delta.toFixed(1)+'%',previous:r.previous,now:r.now,delta:r.delta};s.alerts.unshift(event)}});return event}
function peerCandidates(entries,target,area){return entries.filter(e=>e.id!==target.id&&e.address&&e.sido===target.sido&&e.gu===target.gu&&e.dong===target.dong&&e.areas.some(a=>validArea(a)&&Math.abs(a-area)<=2)).map(e=>({entry:e,area:e.areas.reduce((a,b)=>Math.abs(a-area)<=Math.abs(b-area)?a:b)})).sort((a,b)=>b.entry.sales-a.entry.sales||a.entry.id.localeCompare(b.entry.id))}
function benchmark(target,area,detail,peers,start,end){const summarize=(e,a,d)=>{const t=d.sales.filter(r=>r[2]===a&&r[0]>=start&&r[0]<=end&&r[5]===0&&r[3]>0);return {id:e.id,name:e.name,area:a,count:t.length,unit:A.median(t.map(r=>r[3]/a)),median:A.median(t.map(r=>r[3]))}};
 const subject=summarize(target,area,detail),usable=peers.filter(p=>p.detail).map(p=>summarize(p.entry,p.area,p.detail)).filter(p=>p.count>=3),reference=usable.length>=3?A.median(usable.map(p=>p.unit)):null;
 return {subject,peers:usable,reference,delta:subject.count>=3&&reference!=null?A.percent(subject.unit,reference):null,transactions:usable.reduce((n,p)=>n+p.count,0)}}
function csv(rows){return '\ufeff'+rows.map(row=>row.map(v=>'"'+String(v??'').replace(/^[=+@\-\t\r\n]/,m=>"'"+m).replaceAll('"','""')+'"').join(',')).join('\r\n')}
return {KEY,MAX,key,read,write,change,has,toggle,recent,threshold,storageError:()=>storageError,verified,snapshot,evaluateAlert,applyAlert,peerCandidates,benchmark,csv};
});
