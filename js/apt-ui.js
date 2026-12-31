'use strict';
(()=>{
const A=AptInsight,$=id=>document.getElementById(id),el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e};
const fmt=v=>v==null?'—':Math.round(v).toLocaleString('ko-KR'),money=v=>v==null?'—':(v/10000).toFixed(2)+'억',pct=v=>v==null?'—':(v>0?'+':'')+v.toFixed(1)+'%',date=v=>v?String(v).replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3'):'—';
let catalog=null,entries=[],byId=new Map(),details=new Map(),primary=null,detail=null,comparison=new Map(),limit=40,historyLimit=50,searchTimer,selection=0,refreshToken=0,result=null,compareRun=0,searchMemo=null;
const status=(s,bad=false)=>{$('index-status').textContent=s;$('index-status').classList.toggle('error',bad)};
function optionList(node,values,title,format=x=>String(x)){const v=node.value;node.replaceChildren(...(title?[new Option(title,'')]:[]),...values.map(x=>new Option(format(x),x)));if([...node.options].some(o=>o.value===v))node.value=v}
function loc(e){return [e.sido,e.gu,e.dong,e.address?'지번 '+e.address:'지번 미확인'].join(' · ')}
const loader=IndexRecovery.create({validateCatalog:A.prepare});

async function getDetail(id){
 const path=catalog.buckets[A.bucket(id)];if(!path)throw Error('상세 파일 없음');
 if(!details.has(path)){const p=loader.detail(path,catalog).then(d=>{if(d.schema!==1||!d.units)throw Error('상세 파일 형식 오류');return d.units});details.set(path,p);p.catch(()=>{if(details.get(path)===p)details.delete(path)});while(details.size>12)details.delete(details.keys().next().value)}
 return A.validateDetail((await details.get(path))[id]);
}
function syncGu(){const s=$('sido').value;optionList($('gu'),[...new Set(entries.filter(e=>!s||e.sido===s).map(e=>e.gu))].sort((a,b)=>a.localeCompare(b,'ko')),'전체 시·군·구')}
function renderSearch(){
 if(!catalog)return;
 const key=JSON.stringify([$('query').value,$('sido').value,$('gu').value,limit]);if(!searchMemo||searchMemo.key!==key)searchMemo={key,result:A.search(entries,$('query').value,$('sido').value,$('gu').value,limit)};const q=searchMemo.result;
 $('result-count').textContent=fmt(q.total)+'개 단지 · '+fmt(q.entries.length)+'개 표시';
 $('results').replaceChildren();for(const e of q.entries){
  const row=el('div',null,'ai-result'+(primary?.id===e.id?' is-selected':''));
  const pick=el('button',null,'ai-pick');pick.type='button';pick.append(el('span',e.name),el('small',loc(e)),el('small','매매 '+fmt(e.sales)+'건 · 전세 '+fmt(e.rents)+'건'));pick.onclick=()=>select(e.id,true);
  const add=el('button',comparison.has(e.id)?'✓':'+','ai-add');add.type='button';add.setAttribute('aria-label',e.name+(comparison.has(e.id)?' 비교 제외':' 비교 담기'));add.onclick=()=>toggleCompare(e.id);
  row.append(pick,add);$('results').append(row)
 }
 if(!q.entries.length)$('results').append(el('p','검색 결과가 없습니다. 지역이나 단지명을 확인해 주세요.','ai-muted'));
 $('more-results').hidden=q.total<=limit;
}
function params(){return {start:Number($('from').value),end:Number($('to').value),unknown:$('unknown').checked}}
function safeRange(){if(Number($('from').value)>Number($('to').value))$('to').value=$('from').value}
function areaOptions(node,e,wanted){optionList(node,e.areas,null,x=>x.toFixed(2)+'㎡');if(e.areas.includes(Number(wanted)))node.value=String(Number(wanted));else if(e.areas.length)node.value=String(e.areas.reduce((a,b)=>Math.abs(a-84.95)<=Math.abs(b-84.95)?a:b))}
function metric(label,value,note){const x=el('div',null,'ai-kpi');x.append(el('small',label),el('strong',value),el('span',note));$('kpis').append(x)}
function addRow(host,values){const tr=el('tr');for(const v of values)tr.append(el('td',v));host.append(tr)}
function draw(){
 if(!result||$('detail').hidden)return;const canvas=$('chart'),w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return;
 const dpr=Math.min(devicePixelRatio||1,2);canvas.width=w*dpr;canvas.height=h*dpr;const g=canvas.getContext('2d');g.scale(dpr,dpr);
 const css=getComputedStyle(document.documentElement),color=n=>css.getPropertyValue(n).trim(),series=result.timeline;
 const vals=series.flatMap(x=>[x.sale,x.rent]).filter(v=>v!=null);g.font='11px system-ui';g.fillStyle=color('--rd-muted');
 if(!vals.length){g.textAlign='center';g.fillText('선택 기간에 확인된 거래가 없습니다.',w/2,h/2);return}
 const l=48,r=20,t=16,b=36,min=Math.max(0,Math.floor(Math.min(...vals)/10000-0.5)*10000),max=Math.max(min+10000,Math.ceil(Math.max(...vals)/10000+0.5)*10000);
 const y=v=>t+(max-v)/(max-min)*(h-t-b),x=i=>l+(w-l-r)*(series.length===1?.5:i/(series.length-1));
 g.textAlign='right';for(let i=0;i<=4;i++){const val=min+(max-min)*i/4;g.strokeStyle=color('--rd-line');g.beginPath();g.moveTo(l,y(val));g.lineTo(w-r,y(val));g.stroke();g.fillStyle=color('--rd-muted');g.fillText((val/10000).toFixed(1),l-6,y(val)+4)}
 g.textAlign='center';const step=Math.max(1,Math.ceil(series.length/(w<500?4:8)));series.forEach((m,i)=>{if(i%step===0||i===series.length-1)g.fillText(A.monthText(m.ym).slice(2),x(i),h-14)});
 for(const [key,c] of [['sale','--rd-accent'],['rent','--rd-good']]){
  g.strokeStyle=g.fillStyle=color(c);g.lineWidth=2.4;g.beginPath();let started=false;series.forEach((m,i)=>{if(m[key]==null){started=false;return}if(started)g.lineTo(x(i),y(m[key]));else g.moveTo(x(i),y(m[key]));started=true});g.stroke();
  series.forEach((m,i)=>{if(m[key]!=null){g.beginPath();g.arc(x(i),y(m[key]),3,0,Math.PI*2);g.fill()}})
 }
}
function renderHistory(){
 const host=$('history');host.replaceChildren();if(!result)return;
 for(const r of result.sales.slice(0,historyLimit))addRow(host,[date(r[0]*100+r[1]),r[4]+'층',money(r[3]),r[6]||'미확인',['정상','해제','해제 여부 미확인'][r[5]]]);
 if(!result.sales.length)addRow(host,['거래 기록 없음','—','—','—','—']);
 $('more-history').hidden=result.sales.length<=historyLimit;
 $('history-note').textContent='전체 '+fmt(result.sales.length)+'건 · 해제 '+fmt(result.cancelled)+'건 · 해제 여부 미확인 '+fmt(result.unknown)+'건 (가격 분석에서 기본 제외)';
}
function renderRelated(){
 const host=$('related');host.replaceChildren();if(!primary)return;
 const area=Number($('area').value),list=entries.filter(e=>e.id!==primary.id&&e.sido===primary.sido&&e.gu===primary.gu&&e.dong===primary.dong&&e.areas.includes(area)&&e.address).sort((a,b)=>b.sales-a.sales).slice(0,6);
 for(const e of list){const row=el('div');row.append(el('strong',e.name+' · '+e.address));const button=el('button',comparison.has(e.id)?'비교 제외':'비교 담기');button.onclick=async()=>{await toggleCompare(e.id);renderRelated()};row.append(button);host.append(row)}
 if(!list.length)host.append(el('p','같은 동에서 동일 전용면적 자료가 있는 다른 단지가 없습니다.','ai-muted'));
}
function renderDetail(){
 if(!primary||!detail)return;safeRange();const {start,end,unknown}=params();if(!start||!end)return;
 result=A.metrics(detail,Number($('area').value),start,end,unknown);const r=result;
 const consult=$('consult-open');if(consult)consult.href='consult.html?'+new URLSearchParams({id:primary.id,area:$('area').value,from:start,to:end});;if($('location-open'))$('location-open').href='location.html?'+new URLSearchParams({id:primary.id,area:$('area').value,from:start,to:end});
 $('apt-name').textContent=primary.name;$('apt-address').textContent=loc(primary);$('kpis').replaceChildren();
 metric('최근 매매가',money(r.latest),r.latestDate?date(r.latestDate)+' · 같은 날 중위가':'정상 매매 기록 없음');
 metric('최근 월평균 전세가',money(r.recentRent?.rent),r.recentRent?A.monthText(r.recentRent.ym)+' · '+fmt(r.recentRent.rentCount)+'건':'독립 전세 집계 없음');
 metric('전세가율',r.paired?(r.paired.ratio.toFixed(1)+'%'):'—',r.paired?'같은 달 '+A.monthText(r.paired.ym)+' · '+fmt(r.paired.rentCount)+'건':'동일 월 비교 불가');
 metric('매매·전세 차액',money(r.paired?.gap),r.paired?A.monthText(r.paired.ym)+' · 매매 중위가 − 전세 평균':'동일 월 비교 불가');
 metric('기간 최고가 대비',pct(r.fromPeak),'최고 '+money(r.max)+' · 최저 '+money(r.min));
 metric('기간 최저가 대비',pct(r.fromLow),'최근가 기준 · 역대 가격 아님');
 metric('매매 중위가',money(r.median),'분석 거래 '+fmt(r.count)+'건');
 metric('기간 전세 계약',fmt(r.rentTotal)+'건','독립 전세 집계 · 매매와 중복 계산 안 함');
 metric('계약 해제',fmt(r.cancelled)+'건','해제 여부 미확인 '+fmt(r.unknown)+'건');
 const scope=catalog.months.filter(m=>m[0]>=start&&m[0]<=end),missing=A.monthRange(start,end).length-scope.length,partial=scope.filter(m=>!m[2]||!m[3]).length;
 $('detail-note').textContent=[primary.address?'동·단지명·지번 동일 기준':'지번 미확인 별도 자료 · 단지 동일성 확인 필요',partial||missing?'선택 기간 '+(partial+missing)+'개월 전국 원본 검증/수집 미완료 또는 과거 자료 포함':'선택 기간 전국 매매·전세 원본 검증 완료','최근 거래는 신고·정정 시차가 있습니다.'].join(' · ')+IndexRecovery.sanitizationText(catalog);
 $('monthly').replaceChildren();for(const m of r.timeline)addRow($('monthly'),[A.monthText(m.ym),money(m.sale),fmt(m.tradeCount),money(m.rent),fmt(m.rentCount),m.ratio==null?'—':m.ratio.toFixed(1)+'%']);
 $('floors').replaceChildren();for(const f of r.floors)addRow($('floors'),[f.floor+'층',fmt(f.count),money(f.median)]);if(!r.floors.length)addRow($('floors'),['분석 거래 없음','—','—']);
 if(globalThis.MyInsight){
 const area=Number($('area').value);const saved=MyInsight.has(primary.id,area);
 $('my-save').textContent=saved?'★ 관심 해제':'☆ 관심 등록';
 $('my-save').setAttribute('aria-pressed',String(saved));
 const u=new URL('my.html',location.href);u.search=new URLSearchParams({id:primary.id,area}).toString();$('my-open').href=u.href;
 } 
 $('add-primary').textContent=comparison.has(primary.id)?'비교 제외':'비교 담기';historyLimit=50;renderHistory();draw();renderRelated();renderComparison();globalThis.DealUI?.mount($('apt-deal'),{detail,area:Number($('area').value),catalog,end,known:!!primary.address,key:primary.id+':'+$('area').value});
}
async function select(id,scroll=false,wanted){
 const e=byId.get(id);if(!e)return;const ticket=++selection;primary=e;detail=null;result=null;$('detail').hidden=true;$('empty-detail').hidden=false;$('empty-detail').replaceChildren(el('h2',e.name),el('p','단지 거래 자료를 불러오는 중입니다.'));renderSearch();
 try{const d=await getDetail(id);if(ticket!==selection)return;detail=d;areaOptions($('area'),e,wanted);$('detail').hidden=false;$('empty-detail').hidden=true;renderDetail();globalThis.MyInsight?.recent(id,Number($('area').value));if(scroll&&matchMedia('(max-width:720px)').matches)$('detail').scrollIntoView({block:'start',behavior:'smooth'})}
 catch(err){if(ticket!==selection)return;$('empty-detail').replaceChildren(el('h2','단지 자료를 읽지 못했습니다.'),el('p',err.message));const retry=el('button','다시 시도');retry.onclick=()=>select(id,scroll,wanted);$('empty-detail').append(retry)}
}
async function toggleCompare(id){
 if(comparison.has(id)){comparison.delete(id);renderSearch();if(primary?.id===id)$('add-primary').textContent='비교 담기';renderComparison();return}
 if(comparison.size>=4){status('최대 4개 단지를 비교할 수 있습니다. 다른 단지를 먼저 제외하세요.');return}
 const e=byId.get(id);if(!e)return;if(!primary)select(id);const area=Number($('area').value);comparison.set(id,{area:e.areas.includes(area)?area:e.areas.reduce((a,b)=>Math.abs(a-84.95)<=Math.abs(b-84.95)?a:b),data:null,error:null});renderSearch();if(primary?.id===id)$('add-primary').textContent='비교 제외';renderComparison();
 const item=comparison.get(id);try{item.data=await getDetail(id)}catch(e){item.error=e.message}if(comparison.get(id)===item)renderComparison();
}
function renderComparison(){
 if(detail)renderRelated();++compareRun;const host=$('compare');host.replaceChildren();$('compare-count').textContent=comparison.size+'/4';
 if(!comparison.size){host.append(el('p','검색 결과의 + 버튼 또는 단지 분석의 비교 담기를 선택하세요.','ai-muted'));return}
 const areas=[...comparison.values()].map(x=>x.area),{start,end,unknown}=params();host.append(el('p',A.monthText(start)+' ~ '+A.monthText(end)+(new Set(areas).size>1?' · 면적이 다릅니다. 동일 전용면적으로 맞춰 비교하세요.':' · 동일 전용면적 비교'),new Set(areas).size>1?'ai-warn':'ai-muted'));
 const grid=el('div',null,'ai-compare-grid');
 for(const [id,item] of comparison){const e=byId.get(id);if(!e)continue;const card=el('article',null,'ai-compare-card'),top=el('div',null,'ai-sectionhead'),name=el('button',e.name);name.onclick=()=>select(id,true,item.area);const rm=el('button','제외');rm.onclick=()=>toggleCompare(id);top.append(name,rm);card.append(top,el('p',loc(e),'ai-muted'));
 const label=el('label','전용면적'),sel=el('select');areaOptions(sel,e,item.area);sel.onchange=()=>{item.area=Number(sel.value);renderComparison()};label.append(sel);card.append(label);
 if(item.error)card.append(el('p','조회 실패: '+item.error,'ai-bad'));else if(!item.data)card.append(el('p','불러오는 중...','ai-muted'));else{const m=A.metrics(item.data,item.area,start,end,unknown),dl=el('dl');for(const [label,value] of [['최근 매매가',money(m.latest)],['최근 매매일',date(m.latestDate)],['매매 중위가',money(m.median)],['최근 전세 평균',money(m.recentRent?.rent)],['전세 기준월',m.recentRent?A.monthText(m.recentRent.ym):'—'],['동일월 전세가율',m.paired?m.paired.ratio.toFixed(1)+'%':'—'],['전세가율 기준월',m.paired?A.monthText(m.paired.ym):'—'],['최고가 대비',pct(m.fromPeak)],['매매 / 전세 건수',fmt(m.count)+' / '+fmt(m.rentTotal)]])dl.append(el('dt',label),el('dd',value));card.append(dl)}grid.append(card)
 }host.append(grid)
}
function downloadCsv(){
 if(!result||!primary)return;const cell=v=>'"'+String(v??'').replace(/^[=+@\-\t\r]/,m=>"'"+m).replaceAll('"','""')+'"';
 const rows=[['시도','시군구','동','단지','지번','전용면적','계약일','층','매매금액(만원)','거래유형','계약상태'],...result.sales.map(r=>[primary.sido,primary.gu,primary.dong,primary.name,primary.address,r[2],date(r[0]*100+r[1]),r[4],r[3],r[6],['정상','해제','해제 여부 미확인'][r[5]]])];
 const u=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.map(cell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'})),a=el('a');a.href=u;a.download=primary.name+'_실거래.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);
}
async function share(){if(!primary)return;const p=new URLSearchParams({id:primary.id,area:$('area').value,from:$('from').value,to:$('to').value,unknown:$('unknown').checked?'1':'0'}),u=new URL(location.href);u.search=p.toString();try{await navigator.clipboard.writeText(u.href);status('현재 단지 분석 링크를 복사했습니다.')}catch{prompt('링크를 복사하세요.',u.href)}}
async function init(){
 const ticket=++refreshToken;const previous=primary?.id,chosen=$('area').value,savedComparison=[...comparison].map(([id,item])=>[id,item.area]);status('단지 목록을 확인하는 중입니다.');$('refresh').disabled=true;
 try{const c=await loader.catalog(),prepared=A.prepare(c);if(ticket!==refreshToken)return;catalog=c;entries=prepared;byId=new Map(entries.map(e=>[e.id,e]));details.clear();comparison.clear();searchMemo=null;optionList($('sido'),[...new Set(entries.map(e=>e.sido))].sort((a,b)=>a.localeCompare(b,'ko')),'전국');syncGu();
 const m=c.months.map(x=>x[0]),first=$('from').value,last=$('to').value;optionList($('from'),m,null,A.monthText);optionList($('to'),m,null,A.monthText);$('from').value=m.includes(Number(first))?first:String(m[0]);$('to').value=m.includes(Number(last))?last:String(m.at(-1));
 const p=new URLSearchParams(location.search);if(!previous){for(const k of ['from','to'])if(m.includes(Number(p.get(k))))$(k).value=p.get(k);$('unknown').checked=p.get('unknown')==='1'}
 safeRange();status((loader.source(c)==='backup'?'복구 경로 이용 중 · ':'')+fmt(c.total)+'개 단지 목록 · '+A.monthText(m[0])+' ~ '+A.monthText(m.at(-1))+' · 단지 선택 시 필요한 거래 묶음만 로드'+IndexRecovery.sanitizationText(c));
 renderSearch();let id=previous||p.get('id'),wanted=previous?chosen:p.get('area');
 if(!id&&p.get('name')){
  const candidates=entries.filter(e=>e.name===p.get('name')&&e.sido===p.get('sido')&&e.gu===p.get('gu')&&e.dong===p.get('dong')&&e.address===(p.get('address')||''));
  if(candidates.length===1)id=candidates[0].id;else{$('query').value=p.get('name');$('sido').value=p.get('sido')||'';syncGu();$('gu').value=p.get('gu')||'';renderSearch()}
 }if(byId.has(id))await select(id,false,wanted);else{++selection;primary=null;detail=null;result=null;$('detail').hidden=true;$('empty-detail').hidden=false;$('empty-detail').replaceChildren(el('h2','단지를 선택하세요'),el('p','검색 결과에서 분석할 단지를 선택하세요.'))}
 for(const [id,area] of savedComparison){if(byId.has(id)){await toggleCompare(id);const item=comparison.get(id);if(item&&byId.get(id).areas.includes(area))item.area=area;}}
 renderComparison();
 }catch(e){if(ticket===refreshToken)status('단지 목록을 불러오지 못했습니다. Actions에서 deploy 완료 후 다시 시도하세요. ('+e.message+')',true)}
 finally{if(ticket===refreshToken)$('refresh').disabled=false}
}
$('query').addEventListener('input',()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>{limit=40;renderSearch()},160)});
$('sido').onchange=()=>{limit=40;syncGu();renderSearch()};$('gu').onchange=()=>{limit=40;renderSearch()};
$('clear-search').onclick=()=>{$('query').value='';$('sido').value='';syncGu();$('gu').value='';limit=40;renderSearch()};
$('more-results').onclick=()=>{limit+=40;renderSearch()};$('more-history').onclick=()=>{historyLimit+=50;renderHistory()};
for(const id of ['area','from','to','unknown'])$(id).onchange=()=>{safeRange();if(detail){renderDetail();if(id==='area')globalThis.MyInsight?.recent(primary.id,Number($('area').value))}else renderComparison()};
$('add-primary').onclick=()=>primary&&toggleCompare(primary.id);$('clear-compare').onclick=()=>{comparison.clear();renderSearch();renderComparison();$('add-primary').textContent='비교 담기'};
if(globalThis.MyInsight){
 $('my-save').onclick=()=>{if(!primary||!detail)return;const area=Number($('area').value),was=MyInsight.has(primary.id,area);if(!was&&MyInsight.read().favorites.length>=MyInsight.MAX){status('관심 단지 최대 60개 · MY INSIGHT에서 관리하세요.');return}const saved=MyInsight.toggle(primary.id,area);if(saved&&!was)MyInsight.applyAlert(primary.id,area,MyInsight.snapshot(detail,area,catalog));$('my-save').textContent=saved?'★ 관심 해제':'☆ 관심 등록';$('my-save').setAttribute('aria-pressed',String(saved));status(MyInsight.storageError()?'브라우저 저장 실패 · 현재 탭에서만 유지됩니다.':saved?'관심 단지에 등록했습니다.':'관심 단지에서 해제했습니다.')};
 window.addEventListener('storage',e=>{if(e.key===MyInsight.KEY&&primary&&detail){const saved=MyInsight.has(primary.id,Number($('area').value));$('my-save').textContent=saved?'★ 관심 해제':'☆ 관심 등록';$('my-save').setAttribute('aria-pressed',String(saved))}});
}
$('export').onclick=downloadCsv;$('share').onclick=share;$('refresh').onclick=init;
$('theme').onclick=()=>{const root=document.documentElement;root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('theme',root.dataset.theme)}catch{};draw()};
if('ResizeObserver'in window)new ResizeObserver(draw).observe($('chart'));else window.addEventListener('resize',draw);
new MutationObserver(draw).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
init();
})();
