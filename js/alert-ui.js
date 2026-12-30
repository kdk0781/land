'use strict';
(function(root){
const S=root.SmartAlert,M=root.MyInsight,$=id=>document.getElementById(id);
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n};
const time=v=>v?new Date(v).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}):'—';
const date=v=>v?String(v).replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3'):'—';
const draft=new Map(),expanded=new Set(),prefsKey='realdash.smart-alert.notifications.v1';
const button=(t,fn)=>{const b=el('button',t);b.type='button';b.onclick=fn;return b};
const label=(t,input,cls)=>{const l=el('label',t,cls);input.setAttribute('aria-label',t);l.append(input);return l};
function enabled(){try{return localStorage.getItem(prefsKey)==='on'}catch{return false}}
function preference(v){try{localStorage.setItem(prefsKey,v?'on':'off')}catch{}}
function notificationStatus(message){const b=$('alert-notify'),s=$('alert-notify-status');if(!b||!s)return;const supported=typeof Notification!=='undefined',on=supported&&enabled()&&Notification.permission==='granted';b.textContent=on?'브라우저 알림 끄기':'브라우저 알림 켜기';b.setAttribute('aria-pressed',String(on));b.disabled=!supported;s.textContent=message||(on?'지원 브라우저에서 새 알림을 표시합니다. MY INSIGHT가 열린 동안 확인합니다.':!supported?'이 브라우저는 시스템 알림을 지원하지 않습니다. 페이지 알림함은 사용 가능합니다.':'기본은 페이지 알림함입니다. 브라우저 알림은 권한 허용 시 사용합니다.')}
async function toggleNotification(){if(enabled()&&typeof Notification!=='undefined'&&Notification.permission==='granted'){preference(false);notificationStatus();return}try{const permission=await Notification.requestPermission();preference(permission==='granted');notificationStatus(permission==='granted'?'브라우저 알림을 허용했습니다.':'브라우저 알림 미허용 · 페이지 알림함은 계속 작동합니다.')}catch{notificationStatus('브라우저 알림을 설정할 수 없습니다. 페이지 알림함을 이용하세요.')}}
function notify(events){if(!events.length||!enabled()||typeof Notification==='undefined'||Notification.permission!=='granted')return;try{const n=new Notification('RealDash SMART ALERT',{body:'관심 단지 새 알림 '+events.length+'건 · MY INSIGHT에서 확인하세요.',tag:'realdash-smart-alert',icon:'../ico/favicon.ico'});n.onclick=()=>{window.focus();$('smart-alert-inbox')?.scrollIntoView({block:'start'});n.close()}}catch{notificationStatus('시스템 알림 표시 미지원 · 페이지 알림함에 기록했습니다.')}}
function configure(f,after,status){
 const key=M.key(f.id,f.area),d=el('details',null,'alert-settings'),summary=el('summary','맞춤 알림 설정 · '+(S.rules(f).enabled?'사용 중':'일시 중지'));d.append(summary);d.open=expanded.has(key);d.addEventListener('toggle',()=>{if(d.open)expanded.add(key);else expanded.delete(key)});
 const r=draft.get(key)||S.rules(f),form=el('div',null,'alert-rule-grid'),fields={};
 const check=(k,title)=>{const n=el('input');n.type='checkbox';n.checked=!!r[k];n.dataset.alertField=k;fields[k]=n;const l=el('label',null,'alert-check');l.append(n,el('span',title));form.append(l)};
 const number=(k,title,min,max,step,scale=1)=>{const n=el('input');n.type='number';n.min=String(min);n.max=String(max);n.step=String(step);n.value=r[k]?String(r[k]/scale):'';n.dataset.alertField=k;fields[k]=n;form.append(label(title,n,'alert-field'))};
 const select=(k,title,opt)=>{const n=el('select');for(const [v,t] of opt)n.append(new Option(t,v));n.value=r[k];n.dataset.alertField=k;fields[k]=n;form.append(label(title,n,'alert-field'))};
 check('enabled','이 단지 알림 사용');check('price','가격 변동');select('direction','가격 방향',[['both','상승·하락'],['up','상승만'],['down','하락만']]);number('threshold','가격 변동 기준 (%)',0.1,100,0.1);
 check('high','최근 12개월 신고가');check('low','최근 12개월 신저가');check('volume','거래량 급증');number('volumePct','거래량 증가 기준 (%)',10,1000,1);number('minTrades','각 기간 최소 거래 건수',3,100,1);
 select('targetMode','목표 가격',[['off','사용 안 함'],['below','이하 도달'],['above','이상 도달']]);number('targetPrice','목표 가격 (억원)',0.01,10000,0.01,10000);
 const values=()=>Object.fromEntries(Object.entries(fields).map(([k,n])=>[k,n.type==='checkbox'?n.checked:n.type==='number'?(n.value===''?'':Number(n.value)*(k==='targetPrice'?10000:1)):n.value]));
 for(const n of Object.values(fields))n.addEventListener('input',()=>draft.set(key,values()));
 const save=button('알림 설정 저장',()=>{const v=values();if(!Number.isFinite(v.threshold)||v.threshold<.1||v.threshold>100||!Number.isFinite(v.volumePct)||v.volumePct<10||v.volumePct>1000||!Number.isInteger(v.minTrades)||v.minTrades<3||v.minTrades>100||(v.targetMode!=='off'&&(!Number.isFinite(v.targetPrice)||v.targetPrice<=0||v.targetPrice>100000000))){status('알림 기준 입력값을 확인해 주세요. 가격 0.1~100%, 거래량 10~1000%, 최소 3~100건, 목표가 양수.');return}if(!S.settings(f.id,f.area,{...v,targetPrice:v.targetPrice||0})){status('설정을 저장할 수 없습니다.');return}draft.delete(key);after();status('맞춤 알림 설정 저장 · 변경한 기준은 다음 검증 자료부터 적용됩니다.')});
 d.append(form,el('p','설정 변경 시 기준을 다시 저장합니다. 이전 알림 기록은 보존됩니다.','ai-muted'),save);return d
}
let viewContext=null;
function renderInbox(s,display,aptLink){const host=$('mi-alerts');if(!host)return;viewContext={display,aptLink};const count=S.unread(s),unread=$('alert-unread-count');if(unread)unread.textContent=String(count);
 const list=S.filter(s.alerts,$('alert-type')?.value||'all',!!$('alert-only-unread')?.checked);host.replaceChildren();if(!list.length)host.append(el('p','선택한 조건의 알림이 없습니다.','ai-muted'));
 for(const a of list){const box=el('article',null,'mi-item alert-event'+(a.unread?' alert-new':'')),top=el('div',null,'alert-event-top');top.append(el('span',S.types[a.type||'price']||'가격 변동','alert-type'),el('span',a.unread?'새 알림':'읽음','alert-read'));box.append(top,el('strong',display(a)+' · '+a.area.toFixed(2)+'㎡'),el('strong',a.message,a.type==='low'||a.type==='price'&&a.delta<0?'mi-negative':'mi-positive'));
 const info=a.detail||(S.money(a.previous?.price)+' ('+date(a.previous?.date)+') → '+S.money(a.now?.price)+' ('+date(a.now?.date)+')');
 box.append(el('p',info));if(a.now?.date)box.append(el('p','계약일 '+date(a.now.date)));box.append(el('p','확인 '+time(a.at)));const actions=el('div',null,'mi-actions'),link=el('a','단지 분석','mi-link');link.href=aptLink(a.id,a.area);actions.append(link);if(a.unread&&a.eventId)actions.append(button('읽음 처리',()=>{S.markRead(a.eventId);renderInbox(M.read(),display,aptLink)}));box.append(actions);host.append(box)}
}
function rerender(){if(viewContext)renderInbox(M.read(),viewContext.display,viewContext.aptLink)}
function init(){if(!$('alert-type'))return;$('alert-type').onchange=rerender;$('alert-only-unread').onchange=rerender;$('alert-read-all').onclick=()=>{S.markRead();rerender()};$('alert-notify').onclick=toggleNotification;notificationStatus();$('alert-export').onclick=()=>{const s=M.read(),rows=[['알림 종류','단지','면적(㎡)','알림','근거','확인 시각','읽음'],...s.alerts.map(a=>[S.types[a.type||'price'],viewContext?.display(a)||a.id,a.area,a.message,a.detail||'',time(a.at),a.unread?'미확인':'읽음'])],u=URL.createObjectURL(new Blob([M.csv(rows.map(row=>row.map(v=>typeof v==='string'&&/^\s+[=+@\-]/.test(v)?"'"+v:v)))],{type:'text/csv;charset=utf-8'})),l=el('a');l.href=u;l.download='RealDash_SMART_ALERT.csv';l.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}}
root.SmartAlertUI={configure,renderInbox,init,notify};
})(globalThis);
