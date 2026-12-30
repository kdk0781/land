const assert=require('node:assert/strict');
const mem=new Map();global.localStorage={getItem:k=>mem.get(k)??null,setItem:(k,v)=>mem.set(k,v)};
const S=require('../js/alert-core'),M=require('../js/my-core'),D=require('../js/deal-core');
const id='a'.repeat(24),area=84.95,at='2026-12-30T09:00:00Z';
const p=(price,date=20261101)=>({price,date});
const rec=(date,signal='이전 가격 범위 내',price=100)=>({date,signal,price,priorHigh:110,priorLow:80,provisional:true});
const vol=(end,recent,prior)=>({end,recent,prior,delta:prior?(recent/prior-1)*100:null});
const f={id,area,threshold:3};
function transition(f,o){const r=S.evaluate(f,o,at);return [{...f,smartState:r.state,baseline:r.baseline,last:r.last},r.events]}
let state=f,events;
[state,events]=transition(state,{price:p(100),record:rec(20261101),volume:vol(202611,4,4)});assert.equal(events.length,0);assert.equal(state.baseline.price,100);
[state,events]=transition(state,{price:p(102,20261102),record:rec(20261102),volume:vol(202611,4,4)});assert.equal(events.length,0);
[state,events]=transition(state,{price:p(115,20261103),record:rec(20261103,'최신일 신고가 탐지',115),volume:vol(202611,8,4)});assert.deepEqual(events.map(x=>x.type),['price','high','volume']);
[state,events]=transition(state,{price:p(115,20261103),record:rec(20261103,'최신일 신고가 탐지',115),volume:vol(202611,8,4)});assert.equal(events.length,0);
[state,events]=transition(state,{price:null,record:null,volume:null,reason:'검증 대기'});assert.equal(events.length,0);assert.equal(state.baseline.price,115);
[state,events]=transition(state,{price:p(70,20261104),record:rec(20261104,'최신일 신저가 탐지',70),volume:vol(202611,9,4)});assert.deepEqual(events.map(x=>x.type),['price','low']);
[state,events]=transition(state,{price:p(100,20261101),record:rec(20261101),volume:vol(202610,10,4)});assert.equal(events.length,0);assert.equal(state.last.date,20261104);
let target={...f,alertRules:{price:false,high:false,low:false,volume:false,targetMode:'below',targetPrice:90}};
[target,events]=transition(target,{price:p(100)});assert.equal(events.length,0);
[target,events]=transition(target,{price:p(89,20261102)});assert.equal(events[0].type,'target');
[target,events]=transition(target,{price:p(85,20261103)});assert.equal(events.length,0);
let up={...f,alertRules:{direction:'up',high:false,low:false,volume:false}};
[up,events]=transition(up,{price:p(100)});[up,events]=transition(up,{price:p(90,20261102)});assert.equal(events.length,0);
[up,events]=transition(up,{price:p(105,20261103)});assert.equal(events[0].type,'price');
let paused={...f,alertRules:{enabled:false}};assert.equal(S.evaluate(paused,{price:p(130)},at).events.length,0);
let v={...f,alertRules:{price:false,high:false,low:false,volume:true}};
[v,events]=transition(v,{volume:vol(202610,8,4)});assert.equal(events.length,0); // first high signal is baseline
[v,events]=transition(v,{volume:vol(202611,9,2)});assert.equal(events.length,0); // inadequate prior
[v,events]=transition(v,{volume:vol(202611,9,3)});assert.equal(events[0].type,'volume');
[v,events]=transition(v,{volume:vol(202611,4,4)});[v,events]=transition(v,{volume:vol(202611,8,4)});assert.equal(events.length,0);
const catalog={months:D.months(202501,202612).map(m=>[m,'molit',true,true,'hash'])},d={sales:[[202611,1,area,100,5,0,''],[202611,2,area,999,5,1,''],[202611,3,area,1,5,2,'']],rents:[]};
assert.equal(S.observed(d,area,catalog,{now:202612}).price.price,100);
const bad={months:catalog.months.map(x=>x[0]===202611?[x[0],x[1],false,true,x[4]]:x)};
assert.equal(S.observed(d,area,bad,{now:202612}).price,null);
assert.equal(S.observed(d,area,catalog,{now:202612,known:false}).price,null);
(async()=>{
 M.toggle(id,area);M.recent(id,area);M.change(s=>s.alerts.push({id,area,at,message:'기존 알림'}));
 await S.apply(id,area,{price:p(100),record:rec(20261101),volume:vol(202611,4,4)});
 const hit={price:p(120,20261102),record:rec(20261102,'최신일 신고가 탐지',120),volume:vol(202611,8,4)};
 await S.apply(id,area,hit);await S.apply(id,area,hit);assert.equal(S.unread(),3);assert.equal(M.read().alerts.length,4);assert.equal(M.read().recent.length,1);
 const first=M.read().alerts[0].eventId;S.markRead(first);assert.equal(S.unread(),2);S.markRead();assert.equal(S.unread(),0);assert.equal(S.filter(M.read().alerts,'price').length,2);
 // Saving a changed threshold retains favorites/recent/history and resets only baseline.
 assert.ok(S.settings(id,area,{...S.rules(M.read().favorites[0]),threshold:8}));assert.equal(M.read().favorites[0].baseline,null);assert.equal(M.read().alerts.length,4);
 await S.apply(id,area,hit);assert.equal(S.unread(),0);
 M.change(s=>s.alerts=[]);await S.apply(id,area,hit);assert.equal(M.read().alerts.length,0);
 console.log('SMART ALERT price, directions, records, volume, target, verification, dedup, migration, unread, settings PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
