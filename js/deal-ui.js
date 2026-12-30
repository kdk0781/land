'use strict';
(function(root){
const D=root.DealInsight;
const el=(t,v,c)=>{const n=document.createElement(t);if(v!=null)n.textContent=v;if(c)n.className=c;return n};
const money=v=>Number.isFinite(v)?(v/10000).toFixed(2)+'억':'—';
const number=v=>Number.isFinite(v)?v.toLocaleString('ko-KR'):'—';
const pct=v=>Number.isFinite(v)?(v>0?'+':'')+v.toFixed(1)+'%':'—';
const month=v=>String(v).replace(/^(\d{4})(\d{2})$/,'$1-$2');
const date=v=>v?String(v).replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3'):'—';
function card(label,value,note){const n=el('div',null,'deal-kpi');n.append(el('small',label),el('strong',value),el('span',note));return n}
function grid(items){const n=el('div',null,'deal-grid');for(const item of items)n.append(card(...item));return n}
function view(a,input=null){const {price:p,records:r,activity:t}=a,box=el('div',null,'deal-result'),pos=D.position(p,input);
 box.append(el('h4','실거래 참고 가격 범위'),el('p',month(p.start)+' ~ '+month(p.end)+' · 마감 월 · 동일 전용면적'+(p.floor===null?' · 전체 층':' · '+p.floor+'층')+' · 정상 매매 '+p.count+'건','deal-note'));
 box.append(grid([['중앙 50% 범위',p.ready?money(p.low)+' ~ '+money(p.high):'판단 보류',p.ready?'25~75백분위수':p.reason],['거래 중위가',money(p.mid),'실거래 분포의 중앙값'],['입력 가격 비교',pos?.label||'—',pos?'중위가 대비 '+pct(pos.delta):'가격 입력 및 검증 필요']]));
 if(p.ready){const track=el('div',null,'deal-track');track.append(el('span',money(p.low)),el('span',money(p.mid)),el('span',money(p.high)));box.append(track)}
 box.append(el('h4','신고가·신저가 탐지'),el('p',month(r.start)+' ~ '+month(r.end)+' · 최신 계약일 '+date(r.latestDay)+(r.provisional?' · 당월 잠정':''),'deal-note'),grid([['최신 거래일 중위가',money(r.latest),r.ready?r.signal:r.reason],['기간 최고 / 최저',money(r.high)+' / '+money(r.low),'정상 거래 기준 · 역대 최고·최저 아님'],['이전 거래 비교',money(r.priorHigh)+' / '+money(r.priorLow),'이전 최고·최저 · '+r.priorCount+'건']]));
 box.append(el('h4','거래 활성도'),el('p',month(t.start)+' ~ '+month(t.end)+' · 마감 월 기준 최근 3개월 vs 이전 3개월','deal-note'),grid([['최근 / 이전 거래량',number(t.recent)+' / '+number(t.prior)+'건',t.signal],['거래량 변화',pct(t.delta),t.ready?'직전 동일 기간 대비':'검증 또는 자료 부족'],['마지막 거래일',date(t.lastDay),'공개 자료 내 확인된 계약일']]),el('p','참고 통계이며 감정평가·매물 호가·수익 예측이 아닙니다. 방향·동·수리 상태·연식 등 미반영. 해제 및 해제 여부 미확인 거래 제외. 현재 계약월은 신고·정정으로 달라질 수 있습니다.','deal-note'));
 return box;
}
function mount(host,context){if(!host)return;const {detail,area,catalog,end,known,key}=context,old=host.dataset.dealKey===key,period=old?host.querySelector('[data-deal-period]')?.value:'6',floor=old?host.querySelector('[data-deal-floor]')?.value:'',input=old?host.querySelector('[data-deal-input]')?.value:'';
 host.dataset.dealKey=key;host.replaceChildren();const controls=el('div',null,'deal-controls'),p=el('select'),f=el('select'),i=el('input');p.dataset.dealPeriod='';f.dataset.dealFloor='';i.dataset.dealInput='';for(const n of [3,6,12])p.append(new Option('최근 '+n+'개월',n));p.value=period||'6';f.append(new Option('전체 층',''));for(const n of [...new Set(detail.sales.filter(r=>r[2]===area&&r[5]===0).map(r=>r[4]))].sort((a,b)=>a-b))f.append(new Option(n+'층',n));f.value=floor||'';if(f.selectedIndex<0)f.value='';i.type='number';i.min='0';i.step='0.01';i.placeholder='예: 12.5';i.value=input||'';
 for(const [name,node] of [['가격 분석 기간',p],['가격 분석 층',f],['상담 가격 (억원)',i]]){const l=el('label',name);l.append(node);controls.append(l)}const out=el('div');host.append(controls,out);
 function render(){try{out.replaceChildren(view(D.analyze(detail,area,catalog,{end,period:Number(p.value),floor:f.value===''?null:Number(f.value),known}),i.value===''?null:Number(i.value)*10000))}catch(e){out.replaceChildren(el('p','분석 불가: '+e.message,'deal-note'))}}
 p.onchange=f.onchange=i.oninput=render;render();
}
root.DealUI={view,mount,money,pct,month};
})(globalThis);
