/* SMART ALERT: browser-local, verified public transactions only. */
(function(root,factory){const common=typeof module==='object'&&module.exports;const api=factory(common?require('./apt-core'):root.AptInsight,common?require('./my-core'):root.MyInsight,common?require('./deal-core'):root.DealInsight);if(common)module.exports=api;else root.SmartAlert=api})(globalThis,function(A,M,D){
'use strict';
const types={price:'가격 변동',high:'신고가',low:'신저가',volume:'거래량 급증',target:'목표 가격'};
const clamp=(v,a,b,d)=>Number.isFinite(Number(v))&&String(v).trim()!==''?Math.min(b,Math.max(a,Number(v))):d;
const bool=(v,d)=>typeof v==='boolean'?v:d;
function rules(f){const r=f?.alertRules||{};return {enabled:bool(r.enabled,true),price:bool(r.price,true),direction:['both','up','down'].includes(r.direction)?r.direction:'both',threshold:clamp(r.threshold??f?.threshold,0.1,100,3),high:bool(r.high,true),low:bool(r.low,true),volume:bool(r.volume,true),volumePct:clamp(r.volumePct,10,1000,50),minTrades:Math.round(clamp(r.minTrades,3,100,3)),targetMode:['below','above'].includes(r.targetMode)?r.targetMode:'off',targetPrice:clamp(r.targetPrice,0,100000000,0)}}
function sameRules(a,b){return JSON.stringify(a)===JSON.stringify(b)}
const money=v=>Number.isFinite(v)?(v/10000).toFixed(2)+'억':'—';
const month=m=>String(m).replace(/^(\d{4})(\d{2})$/,'$1-$2');
const pct=v=>(v>0?'+':'')+v.toFixed(1)+'%';
const validSnap=v=>!!(v&&Number.isFinite(v.price)&&v.price>0&&Number.isInteger(v.date));
function settings(id,area,input){let result=false;M.change(s=>{const f=s.favorites.find(x=>M.key(x.id,x.area)===M.key(id,area));if(!f)return;const r=rules({alertRules:input});if(r.targetMode!=='off'&&r.targetPrice<=0)return;if(!sameRules(r,rules(f))){f.alertRules=r;f.threshold=r.threshold;f.smartState=null;f.baseline=null;f.last=null;f.checked=null;f.status='설정 저장 · 다음 검증 자료로 기준 설정'}result=true});return result}
function observed(d,area,c,{now=D.current(),known=true}={}){
 if(!known||!c?.months?.length)return {price:null,record:null,volume:null,reason:'단지 식별 또는 공개 목록 확인 필요'};
 const end=Math.min(c.months.at(-1)[0],now), start=c.months[0][0];
 const price=M.verified(c,start,end)?(()=>{const m=A.metrics(d,area,start,end,false);return m.latest==null?null:{price:m.latest,date:m.latestDate}})():null;
 const a=D.analyze(d,area,c,{end,now,known,period:6}),r=a.records,v=a.activity;
 return {price,record:r.ready?{date:r.latestDay,price:r.latest,signal:r.signal,priorHigh:r.priorHigh,priorLow:r.priorLow,provisional:r.provisional}:null,volume:v.ready?{end:v.end,recent:v.recent,prior:v.prior,delta:v.delta}:null,reason:price?'':'매매 검증 대기 또는 정상 거래 없음'};
}
function evaluate(f,o,at=new Date().toISOString()){
 const r=rules(f),state={...(f.smartState||{})},events=[],notes=[];
 const emit=(type,key,message,detail,extra={})=>events.push({id:f.id,area:f.area,type,eventId:M.key(f.id,f.area)+'|'+type+'|'+key,at,message,detail,unread:true,...extra});
 let baseline=validSnap(f.baseline)?f.baseline:null,last=validSnap(f.last)?f.last:null;
 if(!r.enabled)return {state,events,baseline,last,status:'알림 일시 중지'};
 const snap=validSnap(o.price)?o.price:null;
 if(!snap){notes.push(o.reason||'가격 확인 대기')}
 else if(last&&snap.date<last.date){notes.push('최신 계약일 후퇴 · 정정/해제 가능성 확인 대기')}
 else{
  if(!baseline){baseline=snap;notes.push('기준가 설정')}
  else if(r.price&&(!last||last.date!==snap.date||last.price!==snap.price)){
   const delta=A.percent(snap.price,baseline.price),hit=Math.abs(delta)>=r.threshold&&(r.direction==='both'||r.direction==='up'&&delta>0||r.direction==='down'&&delta<0);
   if(hit){emit('price',baseline.date+':'+baseline.price+'>'+snap.date+':'+snap.price,'기준가 대비 '+pct(delta),money(baseline.price)+' → '+money(snap.price)+(last?.date===snap.date?' · 동일 계약일 정정 가능':''),{previous:baseline,now:snap,delta});baseline=snap}else notes.push('가격 변동 기준 미달');
  }
  if(r.targetMode!=='off'&&r.targetPrice>0){
   const inside=r.targetMode==='below'?snap.price<=r.targetPrice:snap.price>=r.targetPrice;
   if(state.target&&state.target.met===false&&inside){emit('target',snap.date+':'+snap.price+':'+r.targetMode+':'+r.targetPrice,'목표 가격 도달',money(snap.price)+' · 목표 '+money(r.targetPrice)+(r.targetMode==='below'?' 이하':' 이상'),{now:snap})}
   state.target={met:inside,date:snap.date};
  }
  last=snap;
 }
 const record=o.record;
 if((r.high||r.low)&&!record)notes.push('최고·최저가 검증 또는 표본 대기');
 if(record&&(r.high||r.low)){
  const before=state.record;
  if(before&&record.date>before.date){
   if(r.high&&record.signal==='최신일 신고가 탐지')emit('high',record.date,'최근 12개월 신고가 탐지','최신 계약일 중위가 '+money(record.price)+' · 이전 최고 '+money(record.priorHigh)+(record.provisional?' · 당월 잠정':''),{now:{date:record.date,price:record.price}});
   if(r.low&&record.signal==='최신일 신저가 탐지')emit('low',record.date,'최근 12개월 신저가 탐지','최신 계약일 중위가 '+money(record.price)+' · 이전 최저 '+money(record.priorLow)+(record.provisional?' · 당월 잠정':''),{now:{date:record.date,price:record.price}});
  }
  if(!before||record.date>=before.date)state.record={date:record.date};
 }
 const v=o.volume;
 if(r.volume){
  if(!v||v.prior<r.minTrades||v.recent<r.minTrades||!Number.isFinite(v.delta))notes.push('거래량 검증 또는 표본 대기');
  if(v){
   const hit=v.prior>=r.minTrades&&v.recent>=r.minTrades&&Number.isFinite(v.delta)&&v.delta>=r.volumePct,prev=state.volume;
   if(prev&&v.end>=prev.end&&hit&&(v.end>prev.end||(!prev.met&&!prev.fired))){emit('volume',v.end,'최근 3개월 거래량 급증 '+pct(v.delta),month(D.shift(v.end,-2))+' ~ '+month(v.end)+' · 이전 3개월 '+v.prior+'건 → 최근 '+v.recent+'건',{delta:v.delta});state.volume={end:v.end,met:true,fired:true}}
   else if(!prev||v.end>=prev.end)state.volume={end:v.end,met:hit,fired:prev?.end===v.end?!!prev.fired||hit:hit};
  }
 }
 return {state,events,baseline,last,status:events.length?'새 알림 '+events.length+'건':notes.length?notes.join(' · '):'최신 확인 · 신규 알림 없음'}
}
function commit(id,area,o){let events=[];M.change(s=>{const f=s.favorites.find(x=>M.key(x.id,x.area)===M.key(id,area));if(!f)return;const at=new Date().toISOString(),r=evaluate(f,o,at);f.smartState=r.state;f.baseline=r.baseline;f.last=r.last;f.checked=at;f.status=r.status;events=r.events.filter(e=>!s.alerts.some(a=>a.eventId===e.eventId));s.alerts.unshift(...events)});return events}
async function apply(id,area,o){const task=()=>commit(id,area,o);if(typeof navigator!=='undefined'&&navigator.locks?.request){try{return await navigator.locks.request('realdash-smart-alert-v1',task)}catch{return task()}}return task()}
function unread(s=M.read()){return s.alerts.filter(x=>x.unread===true).length}
function markRead(eventId=null){M.change(s=>{for(const a of s.alerts)if(!eventId||a.eventId===eventId)a.unread=false})}
function filter(list,type='all',onlyUnread=false){return list.filter(x=>(type==='all'||(x.type||'price')===type)&&(!onlyUnread||x.unread===true))}
return {types,rules,settings,observed,evaluate,apply,unread,markRead,filter,money};
});
