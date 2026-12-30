'use strict';
(()=>{
const M=MapIntel,C=MarketIntel,A=AptInsight,$=id=>document.getElementById(id);
const el=(tag,t,cls)=>{const e=document.createElement(tag);if(t!=null)e.textContent=t;if(cls)e.className=cls;return e};
const num=x=>Number.isFinite(x)?x.toLocaleString('ko-KR',{maximumFractionDigits:0}):'—',pct=x=>Number.isFinite(x)?(x>0?'+':'')+x.toFixed(1)+'%':'—',money=x=>Number.isFinite(x)?(x/10000).toFixed(2)+'억':'—',price=x=>Number.isFinite(x)?x.toLocaleString('ko-KR',{maximumFractionDigits:1})+'만원/㎡':'—';
const loadMarket=M.createMarketLoader(C),loader=IndexRecovery.create({validateCatalog:A.prepare});
let market=null,catalog=null,entries=[],byId=new Map(),cache=new Map(),selected=null,detail=null,limit=30,ticket=0,run=0,searchTimer,base=false;
const values=(id,array,placeholder,v='')=>{const s=$(id);s.replaceChildren(...(placeholder===null?[]:[new Option(placeholder,'')]),...array.map(x=>new Option(typeof x==='number'?A.monthText(x):x,x)));if(array.map(String).includes(String(v)))s.value=String(v)};
const sort=a=>[...new Set(a)].sort((a,b)=>a.localeCompare(b,'ko'));
const s=()=>$('map-sido').value,g=()=>$('map-gu').value,band=()=>$('map-band').value,n=()=>Number($('map-period').value),key=()=>$('map-metric').value;
const regions=()=>market?[...market.data.map.values()]:[];
function compare(r){return C.compare(market.data,r,C.closedEnd(market.data),n(),band())}
function setRegion(sido='',gu=''){values('map-sido',sort([...regions().map(r=>r.sido),...entries.map(r=>r.sido)].filter(Boolean)),'전국',sido);syncGu(gu);limit=30;checkSelection();renderMarket();renderSearch()}
function checkSelection(){if(selected&&((s()&&selected.sido!==s())||(g()&&selected.gu!==g()))){++ticket;globalThis.SmartMapUI?.reset();selected=null;detail=null;$('map-detail').hidden=true;$('map-detail-status').textContent='선택 지역에서 단지를 다시 선택하세요.'}}
function syncGu(wanted=''){const q=s();values('map-gu',sort([...regions().filter(r=>r.sido===q).map(r=>r.gu),...entries.filter(r=>r.sido===q).map(r=>r.gu)].filter(Boolean)),'전체',wanted);$('map-gu').disabled=!q; }
function kpi(host,title,value,desc='',tone=''){const card=el('div',null,'map-kpi');card.append(el('span',title),el('strong',value,tone?'map-text-'+tone:''),el('small',desc));host.append(card)}
function regionButton(r,cmp,short=false){
 const m=M.metric(cmp,key()),tone=M.tone(m.value,key()),b=el('button',null,'map-region-button map-tone-'+tone);b.type='button';b.setAttribute('aria-pressed',String(s()===r.sido&&g()===r.gu));
 b.append(el('span',short?(M.loc(r.sido)?.[0]||r.sido):r.gu||r.sido),el('strong',pct(m.value)),el('small',tone==='pending'?m.reason:tone==='up'?'▲ 상승·증가':tone==='down'?'▼ 하락·감소':'● 보합'));
 b.onclick=()=>setRegion(r.sido,r.gu);return b;
}
function renderMarket(){
 const markers=$('map-markers'),list=$('map-region-list'),kpis=$('map-market-kpis');markers.replaceChildren();list.replaceChildren();kpis.replaceChildren();
 globalThis.SmartMapUI?.market({market,C,region:s(),gu:g(),key:key(),n:n(),band:band(),select:setRegion});
 if(!market){$('map-range').textContent='지역 시장 자료 확인 불가 · 자료 갱신 후 다시 시도하세요.';return}
 const rs=regions(),end=C.closedEnd(market.data),recent=C.windowMonths(end,n()),prior=C.windowMonths(C.shift(end,-n()),n()),label=a=>a.map(C.fmtMonth).filter((_,i)=>i===0||i===a.length-1).join(' ~ ');
 $('map-range').textContent=label(recent)+' vs '+label(prior);
 const cutoff=key().endsWith('Volume')?10:2; $('map-legend').replaceChildren(...[['up','▲ +'+cutoff+'% 이상'],['flat','● ±'+cutoff+'% 미만'],['down','▼ -'+cutoff+'% 이하'],['pending','검증·표본 대기']].map(([t,v])=>el('span',v,'map-tone-'+t)));
 const provinces=rs.filter(r=>r.sido&&!r.gu);
 for(const r of provinces){const p=M.loc(r.sido);if(!p)continue;const [x,y]=M.position(p),cmp=compare(r),m=M.metric(cmp,key()),tone=M.tone(m.value,key()),anchor=el('span',null,'map-dot map-tone-'+tone);anchor.style.left=x+'%';anchor.style.top=y+'%';const dx=p[3]-x,dy=p[4]-y,line=el('span',null,'map-leader');line.style.left=x+'%';line.style.top=y+'%';line.style.width=Math.hypot(dx,dy*370/320)+'%';line.style.transform='rotate('+Math.atan2(dy*370/320,dx)+'rad)';markers.append(line,anchor);
  const b=regionButton(r,cmp,true);b.classList.add('map-marker');b.style.left=p[3]+'%';b.style.top=p[4]+'%';b.setAttribute('aria-label',r.label+' '+pct(m.value)+(m.reason?' '+m.reason:''));b.title=r.label+' · '+pct(m.value);markers.append(b)
 }
 const local=s()?rs.filter(r=>r.sido===s()&&r.gu):provinces;
 $('map-region-title').textContent=(s()||'전국')+' · '+local.length+'개 지역 · 선택하면 단지 목록도 변경';
 const ranked=local.map(r=>[r,compare(r)]).sort((a,b)=>a[0].label.localeCompare(b[0].label,'ko'));
 for(const [r,c] of ranked)list.append(regionButton(r,c));
 if(!ranked.length)list.append(el('p','세부 지역 시장 자료가 없습니다. 다른 지역을 선택하세요.','map-note'));
 const r=market.data.map.get(C.key(s(),g()));$('map-selected').textContent=(r?.label||[s(),g()].join(' ').trim()||'전국')+' 시장 요약';
 $('map-brief').href=M.marketLink(s(),g(),band(),n());
 if(!r){$('map-reason').textContent='해당 행정구역 비교 자료 없음';return}
 const cmp=compare(r);$('map-reason').textContent=[cmp.trade.ok?'매매 '+cmp.direction+' · '+cmp.activity:'매매 '+cmp.trade.reason,cmp.rent.ok?'전세 비교 가능':'전세 '+cmp.rent.reason].join(' / ');
 for(const [k,title,v,desc] of [['tradePrice','매매 가격 변화',cmp.trade.price,price(cmp.trade.a.value)],['tradeVolume','매매 거래량 변화',cmp.trade.volume,cmp.trade.a.ok?num(cmp.trade.a.count)+'건':'비교 표본 부족'],['rentPrice','전세 보증금 변화',cmp.rent.price,price(cmp.rent.a.value)],['rentVolume','전세 계약량 변화',cmp.rent.volume,cmp.rent.a.ok?num(cmp.rent.a.count)+'건':'비교 표본 부족']])kpi(kpis,title,pct(v),desc,M.tone(v,k))
}
function toggleBase(on){
 base=on;const stage=$('map-stage'),host=$('map-tiles'),btn=$('map-base');btn.setAttribute('aria-pressed',String(on));btn.textContent=on?'배경 지도 숨기기':'실제 배경 지도 표시';$('map-attribution').hidden=!on;
 stage.classList.remove('map-has-base');host.replaceChildren();$('map-base-status').textContent=on?'OSM 배경 지도 로딩 중…':'위치 개략도';
 if(!on)return;let loaded=0,failed=0;const tiles=M.tiles();
 function monitor(){if(!base)return;if(loaded)stage.classList.add('map-has-base');if(loaded+failed===tiles.length)$('map-base-status').textContent=failed?'일부 배경 지도 로딩 실패 · 위치 개략도 유지':'OSM 실제 배경 지도'}
 for(const t of tiles){const img=el('img');img.alt='';img.style.left=t.left+'%';img.style.top=t.top+'%';img.style.width=t.width+'%';img.style.height=t.height+'%';img.referrerPolicy='strict-origin-when-cross-origin';img.onload=()=>{if(img.isConnected){loaded++;monitor()}};img.onerror=()=>{if(img.isConnected){failed++;monitor()}};host.append(img);img.src='https://tile.openstreetmap.org/'+t.z+'/'+t.x+'/'+t.y+'.png'}
}
function renderSearch(){
 const host=$('map-results');host.replaceChildren();$('map-more').hidden=true;if(!catalog){$('map-count').textContent='단지 목록 확인 불가 · 자료 갱신 후 다시 시도하세요.';return}
 const result=A.search(entries,$('map-query').value,s(),g(),limit);$('map-count').textContent=(s()?[s(),g()].filter(Boolean).join(' '):'전국')+' · '+num(result.total)+'개 단지 · '+num(result.entries.length)+'개 표시';
 for(const e of result.entries){const b=el('button',null,'map-result');b.type='button';b.setAttribute('aria-pressed',String(selected?.id===e.id));b.append(el('strong',e.name),el('small',[e.sido,e.gu,e.dong,e.address?'지번 '+e.address:'지번 미확인'].join(' · ')),el('small','매매 '+num(e.sales)+'건 · 전세 '+num(e.rents)+'건'));b.onclick=()=>pick(e);host.append(b)}
 if(!result.total)host.append(el('p','검색 결과가 없습니다. 지역 또는 검색어를 변경하세요.','map-note'));$('map-more').hidden=result.total<=limit;
}
async function pick(e){
 const current=++ticket;globalThis.SmartMapUI?.reset();selected=e;detail=null;$('map-detail').hidden=true;$('map-detail-status').textContent=e.name+' 거래 자료 확인 중…';renderSearch();
 try{
  const path=catalog.buckets[A.bucket(e.id)];if(!cache.has(path)){const p=loader.detail(path,catalog);cache.set(path,p);p.catch(()=>{if(cache.get(path)===p)cache.delete(path)});while(cache.size>12)cache.delete(cache.keys().next().value)}
  const d=await cache.get(path);if(current!==ticket)return;detail=A.validateDetail(d.units[e.id]);
  $('map-apt-area').replaceChildren(...e.areas.map(a=>new Option(a.toFixed(2)+'㎡',a)));$('map-apt-area').value=String(M.chooseArea(e.areas));const ys=catalog.months.map(m=>m[0]);values('map-from',ys,null,ys[0]);values('map-to',ys,null,ys.at(-1));
  $('map-detail').hidden=false;renderDetail();if(matchMedia('(max-width:760px)').matches)$('map-detail-status').scrollIntoView({block:'start'});
 }catch(err){if(current===ticket)$('map-detail-status').textContent='상세 자료를 읽지 못했습니다. 단지를 다시 선택하세요. ('+err.message+')'}
}
function renderDetail(){
 if(!selected||!detail)return;const area=Number($('map-apt-area').value),from=Number($('map-from').value);let to=Number($('map-to').value);if(from>to){to=from;$('map-to').value=String(from)}
 const e=selected,r=A.metrics(detail,area,from,to,false),host=$('map-apt-kpis');$('map-apt-name').textContent=e.name;$('map-address').textContent=[e.sido,e.gu,e.dong,e.address?'지번 '+e.address:'지번 미확인'].join(' · ');$('map-apt-link').href=M.aptLink(e,area,from,to);$('map-my-link').href='my.html?'+new URLSearchParams({id:e.id,area});$('map-address-link').href=M.searchLink(e);
 const scope=catalog.months.filter(m=>m[0]>=from&&m[0]<=to),partial=A.monthRange(from,to).length-scope.length+scope.filter(m=>!m[2]||!m[3]).length;
 $('map-detail-status').textContent=(partial?'전국 원본 검증·수집 대기 '+partial+'개월 포함':'선택 기간 전국 매매·전세 원본 검증 완료')+' · '+(loader.source(catalog)==='backup'?'독립 복구 경로':'Pages 공개 경로')+IndexRecovery.sanitizationText(catalog);
 host.replaceChildren();kpi(host,'최근 정상 매매가',money(r.latest),r.latestDate?String(r.latestDate).replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3'):'거래 없음');kpi(host,'최근 월평균 전세가',money(r.recentRent?.rent),r.recentRent?A.monthText(r.recentRent.ym)+' · '+r.recentRent.rentCount+'건':'계약 없음');kpi(host,'같은 달 전세가율',Number.isFinite(r.paired?.ratio)?r.paired.ratio.toFixed(1)+'%':'—',r.paired?A.monthText(r.paired.ym):'비교 가능 자료 없음');kpi(host,'매매·전세 차액',money(r.paired?.gap),r.paired?A.monthText(r.paired.ym):'비교 가능 자료 없음');kpi(host,'기간 매매 중위가',money(r.median),num(r.count)+'건');kpi(host,'기간 전세 계약',num(r.rentTotal)+'건','독립 전세 집계');
 const snapshot=catalog;globalThis.SmartMapUI?.detail({entry:e,entries,area,from,to,getDetail:async peer=>A.validateDetail((await loader.detail(snapshot.buckets[A.bucket(peer.id)],snapshot)).units[peer.id])});
 const tbody=$('map-timeline');tbody.replaceChildren();for(const m of [...r.timeline].reverse()){const row=el('tr'),check=catalog.months.find(x=>x[0]===m.ym);for(const v of [A.monthText(m.ym),money(m.sale),num(m.tradeCount),money(m.rent),num(m.rentCount),(check?.[2]&&check?.[3]?'원본 확인':'확인 대기')+(m.ym>=C.current()?' · 잠정':'')])row.append(el('td',v));tbody.append(row)}
}
async function init(){
 const current=++run;++ticket;globalThis.SmartMapUI?.reset();const oldS=s(),oldG=g();market=null;catalog=null;entries=[];byId.clear();cache.clear();selected=null;detail=null;$('map-refresh').disabled=true;$('map-status').textContent='시장 자료와 단지 목록 확인 중…';$('map-detail').hidden=true;$('map-detail-status').textContent='단지를 선택하세요.';renderMarket();renderSearch();
 const [m,c]=await Promise.allSettled([loadMarket(),loader.catalog()]);if(current!==run)return;
 let msgs=[];if(m.status==='fulfilled'){market=m.value;msgs.push(market.source+' · '+C.fmtMonth(market.data.ys[0])+' ~ '+C.fmtMonth(market.data.ys.at(-1))+' · 시장 원본 버전 일치')}else msgs.push('시장 분석 불가: '+m.reason.message);
 if(c.status==='fulfilled'){try{const next=c.value;if(market&&JSON.stringify(next.months)!==JSON.stringify(market.months))throw Error('시장 자료와 단지 목록 버전 불일치 · 자료 갱신 필요');entries=A.prepare(next);catalog=next;byId=new Map(entries.map(e=>[e.id,e]));msgs.push(num(catalog.total)+'개 단지 · '+(loader.source(catalog)==='backup'?'독립 복구 경로':'Pages 공개 경로')+IndexRecovery.sanitizationText(catalog))}catch(e){msgs.push('단지 분석 불가: '+e.message)}}else msgs.push('단지 분석 불가: '+c.reason.message);
 $('map-status').textContent=msgs.join(' / ');setRegion(oldS,oldG);$('map-refresh').disabled=false;
}
$('theme').onclick=()=>{const root=document.documentElement;root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('theme',root.dataset.theme)}catch{}};
$('map-base').onclick=()=>toggleBase(!base);$('map-refresh').onclick=init;$('map-reset').onclick=()=>setRegion();$('map-search-all').onclick=()=>{setRegion();$('map-query').focus()};
$('map-sido').onchange=()=>setRegion(s());$('map-gu').onchange=()=>{limit=30;checkSelection();renderMarket();renderSearch()};
for(const id of ['map-metric','map-band','map-period'])$(id).onchange=renderMarket;
$('map-query').oninput=()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>{limit=30;renderSearch()},150)};$('map-more').onclick=()=>{limit+=30;renderSearch()};
for(const id of ['map-apt-area','map-from','map-to'])$(id).onchange=renderDetail;
init();
})();
