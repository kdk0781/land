'use strict';
const C=RDLab,$=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
const fmt=n=>Number.isFinite(n)?n.toLocaleString('ko-KR',{maximumFractionDigits:0}):'—';
const money=n=>Number.isFinite(n)?(n/10000).toFixed(2)+'억':'—';
const percent=n=>Number.isFinite(n)?(n>0?'+':'')+n.toFixed(1)+'%':'—';
const dstr=r=>C.monthText(r[6])+'-'+String(r[7]).padStart(2,'0');
const parseMonth=s=>Number(String(s||'').replace('-',''));
const today=()=>parseMonth(new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit'}).format(new Date()));
const read=(k,def)=>{try{return JSON.parse(localStorage.getItem(k))??def}catch{return def}};
const store=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v));return true}catch{return false}};
let watch=new Set((Array.isArray(read('realdash.watch.v2',[]))?read('realdash.watch.v2',[]):[]).filter(x=>typeof x==='string').slice(0,30));
let picks=(Array.isArray(read('realdash.lab.compare',[]))?read('realdash.lab.compare',[]):[]).filter(x=>typeof x==='string').slice(0,4);
let manifest,meta=new Map(),loaded=new Map(),cache=new Map(),rows=[],months=[],scope=[],activeRows=[],unitList=[],unitMap=new Map(),monthly=[],limit=12,missing=[],running=false,applied=null,toastTimer;
const option=(v,label=v)=>new Option(label,v);
function selectOptions(id,values,placeholder,current){const el=$(id),v=current??el.value;el.replaceChildren(option('',placeholder),...values.map(x=>option(x)));if(v&&!values.includes(v))el.append(option(v,v+' (거래 없음)'));el.value=v||''}
function regionOptions(sido=$('sido').value,gu=$('gu').value,dong=$('dong').value){
 selectOptions('sido',[...new Set(rows.map(r=>r[0]))].sort(),'전국',sido);
 const s=$('sido').value;
 selectOptions('gu',s?[...new Set(rows.filter(r=>r[0]===s).map(r=>r[1]))].sort():[],'전체',gu);$('gu').disabled=!s;
 const q=$('gu').value;
 selectOptions('dong',q?[...new Set(rows.filter(r=>r[0]===s&&r[1]===q).map(r=>r[2]))].sort():[],'전체',dong);$('dong').disabled=!q;
 suggestions();
}
function suggestions(){const q=$('q').value.toLowerCase().trim(),s=$('sido').value,g=$('gu').value,d=$('dong').value;const names=new Set();for(const r of rows){if((!s||r[0]===s)&&(!g||r[1]===g)&&(!d||r[2]===d)&&(!q||r[3].toLowerCase().includes(q)))names.add(r[3]);if(names.size>=80)break}$('apt-suggestions').replaceChildren(...[...names].sort().map(x=>option(x)))}
function theme(){document.documentElement.dataset.theme=document.documentElement.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('theme',document.documentElement.dataset.theme)}catch{};themeButton()}
function themeButton(){$('theme').textContent=document.documentElement.dataset.theme==='dark'?'☀':'☾'}
function toast(msg){clearTimeout(toastTimer);$('toast').textContent=msg;$('toast').hidden=false;toastTimer=setTimeout(()=>$('toast').hidden=true,3500)}
function err(msg=''){$('error').textContent=msg;$('error').hidden=!msg}
function busy(v){running=v;for(const id of ['apply','refresh','reset','share','csv','units-csv'])$(id).disabled=v;document.querySelectorAll('[data-period]').forEach(x=>x.disabled=v)}
function dateBounds(){const a=C.monthText(manifest.months[0].month),b=C.monthText(manifest.months.at(-1).month);for(const id of ['from','to']){$(id).min=a;$(id).max=b}}
function preset(n){const end=manifest.months.at(-1).month,first=manifest.months[0].month;const start=Math.max(first,C.indexMonth(C.monthIndex(end)-n+1));$('from').value=C.monthText(start);$('to').value=C.monthText(end);presetHighlight()}
function presetHighlight(){let n=0;try{n=C.range(parseMonth($('from').value),parseMonth($('to').value)).length}catch{}document.querySelectorAll('[data-period]').forEach(x=>{const yes=Number(x.dataset.period)===n;x.classList.toggle('selected',yes);x.setAttribute('aria-pressed',String(yes))})}
async function request(path){const r=await fetch(path,{cache:'no-store',signal:AbortSignal.timeout(60000)});if(!r.ok)throw Error('HTTP '+r.status);return r}
async function getManifest(){manifest=C.validateManifest(await (await request('../manifest.json?check='+Date.now())).json());meta=new Map(manifest.months.map(m=>[m.month,m]));dateBounds()}
async function monthRows(m){const k=m.file+'?v='+encodeURIComponent(m.hash||m.fetchedAt||Date.now());if(cache.has(k))return cache.get(k);const buf=await(await request('../'+k)).arrayBuffer();
 if(globalThis.crypto?.subtle&&/^[a-f0-9]{16}$/i.test(m.hash||'')){const a=await crypto.subtle.digest('SHA-256',buf);const hash=Array.from(new Uint8Array(a),v=>v.toString(16).padStart(2,'0')).join('');if(!hash.startsWith(m.hash.toLowerCase()))throw Error('파일 해시 불일치')}
 const list=C.validateRows(JSON.parse(new TextDecoder().decode(buf)),m);cache.set(k,list);while(cache.size>12)cache.delete(cache.keys().next().value);return list;
}
function readFilters(){const f={from:parseMonth($('from').value),to:parseMonth($('to').value),sido:$('sido').value,gu:$('gu').value,dong:$('dong').value,q:$('q').value,area:$('area').value,exact:Number($('exact').value||0),min:Number($('min').value||0)*10000,max:Number($('max').value||0)*10000,unknown:$('unknown').checked,broker:$('broker').checked,watch:$('watchOnly').checked,watchSet:watch};
 if(!Number.isFinite(f.exact)||f.exact<0)throw Error('전용면적을 확인하세요.');
 if(f.min<0||f.max<0||f.max&&f.min>f.max)throw Error('가격 범위를 확인하세요.');
 if(f.from<manifest.months[0].month||f.to>manifest.months.at(-1).month)throw Error('공개된 계약월 범위 내에서 선택하세요.');
 return f;
}
async function apply({initial=null}={}){
 if(running||!manifest)return;let requested,f;
 try{f=readFilters();requested=C.range(f.from,f.to)}catch(e){err(e.message);return}
 busy(true);err();$('status').textContent='월별 파일 확인 중…';
 try{
 const next=new Map(),failed=[];
 for(let i=0;i<requested.length;i+=3){const batch=requested.slice(i,i+3);const res=await Promise.allSettled(batch.map(ym=>{const m=meta.get(ym);return m?monthRows(m):Promise.reject(Error('미수집 월'))}));res.forEach((r,j)=>{if(r.status==='fulfilled')next.set(batch[j],r.value);else failed.push(batch[j])});$('status').textContent='월별 데이터 준비 '+Math.min(i+3,requested.length)+' / '+requested.length}
 loaded=next;missing=failed;months=requested;rows=[...loaded.values()].flat();
 const region=initial||f;regionOptions(region.sido,region.gu,region.dong);
 f=readFilters();applied=f;scope=C.filter(rows,f);activeRows=scope.filter(r=>C.active(r,f.unknown));monthly=C.series(activeRows,months);
 unitList=C.units(activeRows);unitMap=new Map(unitList.map(u=>[u.id,u]));limit=12;
 renderAll();$('results').hidden=false;
 const tradeGaps=months.filter(ym=>!C.completeness(meta.get(ym))),rentGaps=months.filter(ym=>!C.rentComplete(meta.get(ym)));
 const last=manifest.latestDate?String(manifest.latestDate).replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3'):'미확인';
 const notes=['최신 공개 계약일 '+last,loaded.size+'/'+months.length+'개월 불러오기 완료', '매매 수집 확인 '+(months.length-tradeGaps.length)+'/'+months.length+'개월','전세 수집 확인 '+(months.length-rentGaps.length)+'/'+months.length+'개월'];
 if(failed.length)notes.push('자료 불러오기 실패 또는 미수집 '+failed.map(C.monthText).join(', '));
 if(months.includes(today()))notes.push('이번 달은 신고 진행 중');
 $('status').classList.toggle('warn',!!(failed.length||tradeGaps.length||rentGaps.length));$('status').textContent=notes.join(' · ');
 renderFilterNote();
 presetHighlight();
 }catch(e){err('분석 실패: '+e.message);$('results').hidden=true;$('status').textContent='조회 조건을 확인하고 다시 시도하세요.'}finally{busy(false)}
}
function renderFilterNote(){const f=applied||{};$('filter-note').textContent=[f.sido||'전국',f.gu,f.dong,f.q?'‘'+f.q+'’':'',f.exact?f.exact+'㎡':f.area&&f.area!=='all'?$('area').selectedOptions?.[0]?.textContent||f.area:'전체 면적',f.min||f.max?'가격 '+(f.min?money(f.min):'제한 없음')+' ~ '+(f.max?money(f.max):'제한 없음'):'',f.watch?'관심 단지':'','분석 '+fmt(activeRows.length)+'건','해제 '+fmt(scope.filter(r=>r[10]===true).length)+'건 제외'].filter(Boolean).join(' · ')}
function metric(label,v,note){return '<div class="kpi"><small>'+esc(label)+'</small><strong>'+esc(v)+'</strong><span>'+esc(note)+'</span></div>'}
function renderAll(){const m=C.metrics(activeRows);$('kpis').innerHTML=metric('매매 거래량(해제 제외)',fmt(m.n)+'건',m.unknown?'해제 여부 미확인 '+fmt(m.unknown)+'건 포함':'해제 여부 미확인 거래 없음')+metric('매매 중간가격(중위가)',money(m.median),'중간 50% '+money(m.q1)+' ~ '+money(m.q3))+metric('평당 중간가격',m.unit===null?'—':fmt(m.unit)+'만원','전용면적 3.3058㎡당')+metric('전세가율(연결된 전세)',m.ratio===null?'—':m.ratio.toFixed(1)+'%','전세가 연결된 매매 '+fmt(m.ratioN)+'건의 중간 비율');renderTrend();renderDistribution();renderMonthly();renderCompare();renderUnits()}
function renderTrend(){
 const top=Math.max(1,...monthly.map(x=>x.median||0));$('trend-chart').innerHTML='<div class="plot" aria-label="월별 매매 중간가격(중위가) 막대 그래프">'+monthly.map(x=>'<div class="plot-item" title="'+C.monthText(x.ym)+' · '+money(x.median)+' · '+fmt(x.n)+'건"><b>'+money(x.median)+'</b><div class="plot-col" style="height:'+Math.max(2,(x.median||0)/top*145)+'px;opacity:'+(x.n?1:.2)+'"></div><span>'+String(x.ym).slice(2,4)+'.'+String(x.ym).slice(4)+'</span></div>').join('')+'</div><p class="muted">세로축 0원 기준 · 막대 없음은 확인된 거래 없음</p>';
}
function renderDistribution(){const counts=C.distribution(activeRows),labels=['3억 미만','3~5억','5~7억','7~10억','10~15억','15~20억','20억 이상'],max=Math.max(1,...counts);$('distribution').innerHTML=counts.map((n,i)=>'<div class="dist-row"><span>'+labels[i]+'</span><div class="rail" role="img" aria-label="'+n+'건"><div class="fill" style="width:'+n/max*100+'%"></div></div><b>'+fmt(n)+'건</b></div>').join('')+'<p class="muted">구간 시작값 포함 · 종료값 미포함</p>'}
function statusOf(ym){if(!loaded.has(ym))return '자료 없음';if(!C.completeness(meta.get(ym)))return meta.get(ym)?.source==='legacy'?'과거 전국 수집 대기':'매매 일부 미수집';if(!C.rentComplete(meta.get(ym)))return '전세 일부 미수집';return ym===today()?'신고 진행':'지역 완료'}
function deltaAt(i){const a=monthly[i],b=monthly[i-1];return C.compareMonth(a,b,meta,loaded,today())?C.cmp(a.median,b.median):null}
function renderMonthly(){$('monthly').innerHTML=monthly.map((x,i)=>{const d=deltaAt(i),st=statusOf(x.ym);return '<tr><td>'+C.monthText(x.ym)+'</td><td>'+(loaded.has(x.ym)?fmt(x.n):'—')+'</td><td>'+money(x.median)+'</td><td class="'+(d!==null&&d>0?'good':d!==null&&d<0?'warn':'')+'">'+percent(d)+'</td><td>'+(x.unit===null?'—':fmt(x.unit)+'만')+'</td><td>'+(x.ratio===null?'—':x.ratio.toFixed(1)+'% <small>('+fmt(x.ratioN)+')</small>')+'</td><td class="'+(st==='지역 완료'?'good':'warn')+'">'+esc(st)+'</td></tr>'}).join('')}
function fullUnitMap(){const f=applied||{};const base=rows.filter(r=>C.active(r,f.unknown)&&(!f.broker||!r[11].includes('직거래')));const out=new Map(picks.map(k=>[k,[]]));for(const r of base){const k=C.key(r);if(out.has(k))out.get(k).push(r)}return out}
function labelOf(k){try{const p=JSON.parse(k);return Array.isArray(p)&&p.length===6?[p[3],p[4]?'지번 '+p[4]:'지번 미확인',p[5]+'㎡',p.slice(0,3).join(' ')]:[k]}catch{return [k]}}
function renderCompare(){const list=fullUnitMap();$('compare-count').textContent=picks.length+'/4';$('compare-clear').disabled=!picks.length;
 if(!picks.length){$('compare').innerHTML='<div class="empty">단지 탐색에서 비교 담기를 선택하세요.</div>';return}
 const all=picks.map(k=>{const rs=list.get(k)||[],m=C.metrics(rs),u=labelOf(k);return {k,rs,m,u,series:C.series(rs,months)}});
 const areas=new Set(all.map(x=>x.u[2]));$('compare').innerHTML=(areas.size>1?'<div class="status warn">서로 다른 전용면적입니다. 총가격의 직접 비교에 유의하세요.</div>':'')+
 '<div class="compare-grid">'+all.map(x=>'<article class="compare-card"><h3>'+esc(x.u[0])+'</h3><p class="muted">'+esc(x.u.slice(1).join(' · '))+'</p><strong>'+money(x.m.median)+'</strong><p class="muted">중위가 · '+fmt(x.m.n)+'건 · 평당 '+fmt(x.m.unit)+'만</p><button data-remove="'+esc(x.k)+'">비교 제외</button></article>').join('')+'</div><div class="table-wrap"><table><thead><tr><th>계약월</th>'+all.map(x=>'<th>'+esc(x.u[0])+' '+esc(x.u[2])+'</th>').join('')+'</tr></thead><tbody>'+months.map((ym,i)=>'<tr><td>'+C.monthText(ym)+'</td>'+all.map(x=>'<td>'+money(x.series[i].median)+' <small>('+fmt(x.series[i].n)+')</small></td>').join('')+'</tr>').join('')+'</tbody></table></div><p class="muted">비교 단지는 선택 기간 전체 자료에서 조회합니다. 지역·가격·관심 단지 필터와 독립적이며 중위가는 표본 구성의 영향을 받습니다.</p>';
}
function sortedUnits(){const sort=$('sort').value;return [...unitList].sort((a,b)=>sort==='low'?a.median-b.median:sort==='high'?b.median-a.median:sort==='recent'?(b.latest[6]*100+b.latest[7])-(a.latest[6]*100+a.latest[7])||b.n-a.n:b.n-a.n||b.median-a.median)}
function renderUnits(){const list=sortedUnits();$('unit-count').textContent=fmt(list.length)+'개';$('units').innerHTML=list.length?list.slice(0,limit).map(u=>{const r=u.row,k=esc(u.id),w=watch.has(C.watchKey(r));return '<article class="unit"><div><p class="muted">'+esc(r[0]+' '+r[1]+' '+r[2])+'</p><h3>'+esc(r[3])+' · '+r[4].toFixed(2)+'㎡</h3><p class="muted">'+esc(r[13]?'지번 '+r[13]:'지번 미확인')+' · '+fmt(u.n)+'건</p></div><div><div class="price">'+money(u.median)+'</div><p class="muted">중위가 · 최근 '+money(u.latest[8])+' ('+dstr(u.latest)+')</p><p class="muted">기간 최저 '+money(u.min)+' / 최고 '+money(u.max)+'</p></div><div class="unit-foot"><button data-detail="'+k+'">거래 내역</button><button data-watch="'+k+'" class="'+(w?'chosen':'')+'" aria-pressed="'+w+'">'+(w?'★ 관심 해제':'☆ 관심 등록')+'</button><button data-pick="'+k+'" class="'+(picks.includes(u.id)?'chosen':'')+'" aria-pressed="'+picks.includes(u.id)+'">'+(picks.includes(u.id)?'비교 제외':'비교 담기')+'</button></div></article>'}).join(''):'<div class="empty">조건에 맞는 거래가 없습니다. 필터를 완화하거나 기존 자료 포함 여부를 확인하세요.</div>';$('more').hidden=limit>=list.length}
function togglePick(k){if(picks.includes(k))picks=picks.filter(x=>x!==k);else if(picks.length>=4){toast('최대 4개까지 비교할 수 있습니다.');return}else picks.push(k);store('realdash.lab.compare',picks);renderCompare();renderUnits()}
function toggleWatch(k){const u=unitMap.get(k);if(!u)return;const id=C.watchKey(u.row);if(watch.has(id))watch.delete(id);else if(watch.size>=30){toast('관심 단지는 최대 30개입니다.');return}else watch.add(id);const saved=store('realdash.watch.v2',[...watch]);toast(saved?'관심 단지 목록을 갱신했습니다.':'이 브라우저는 저장이 제한되어 있습니다.');if(applied?.watch){scope=C.filter(rows,{...applied,watchSet:watch});activeRows=scope.filter(r=>C.active(r,applied.unknown));monthly=C.series(activeRows,months);unitList=C.units(activeRows);unitMap=new Map(unitList.map(x=>[x.id,x]));renderAll();renderFilterNote()}else renderUnits()}
function detail(k){const u=unitMap.get(k);if(!u)return;const rs=scope.filter(r=>C.key(r)===k&&C.active(r,applied.unknown)).sort((a,b)=>(b[6]*100+b[7])-(a[6]*100+a[7]));$('detail-title').textContent=u.row[3]+' · '+u.row[4].toFixed(2)+'㎡';$('detail-sub').textContent=u.row.slice(0,3).join(' ')+' · '+(u.row[13]?'지번 '+u.row[13]:'지번 미확인')+' · '+fmt(rs.length)+'건';$('detail-body').innerHTML='<div class="kpis">'+metric('최저',money(u.min),'관측 표본')+metric('중위가',money(u.median),'관측 표본')+metric('최고',money(u.max),'관측 표본')+metric('평당 중간가격',fmt(u.unit)+'만','전용 기준')+'</div><div class="table-wrap"><table><thead><tr><th>계약일</th><th>층</th><th>매매가</th><th>평균 매칭 전세</th><th>해제 확인</th><th>거래유형</th></tr></thead><tbody>'+rs.slice(0,200).map(r=>'<tr><td>'+dstr(r)+'</td><td>'+r[5]+'</td><td>'+money(r[8])+'</td><td>'+(r[9]>0?money(r[9]):'—')+'</td><td>'+(r[10]===null?'미확인':'미해제')+'</td><td>'+esc(r[11]||'—')+'</td></tr>').join('')+'</tbody></table></div>'+(rs.length>200?'<p class="muted">최근 200건 표시</p>':'');$('detail').showModal()}
function download(name,lines){const url=URL.createObjectURL(new Blob(['\ufeff',lines.map(r=>r.map(C.csvCell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function monthlyCSV(){if(!applied)return;download('RealDash_월별_'+C.monthText(applied.from)+'_'+C.monthText(applied.to)+'.csv',[['계약월','거래량','중위가(만원)','전월대비(%)','평당 중간가격(만원)','전세가율(연결된 전세)(%)','매칭 매매행수','상태'],...monthly.map((r,i)=>[C.monthText(r.ym),loaded.has(r.ym)?r.n:null,r.median,deltaAt(i),r.unit,r.ratio,r.ratioN,statusOf(r.ym)])])}
function unitsCSV(){if(!applied)return;download('RealDash_단지면적_'+C.monthText(applied.from)+'_'+C.monthText(applied.to)+'.csv',[['시도','시군구','동','단지','지번','전용면적','거래량','매매 중간가격(중위가)(만원)','최저','최고','평당 중간가격','최근 계약일','수집 범위 미확인 월'],...sortedUnits().map(u=>[...u.row.slice(0,4),u.row[13],u.row[4],u.n,u.median,u.min,u.max,u.unit,dstr(u.latest),months.filter(ym=>!loaded.has(ym)||!C.completeness(meta.get(ym))).map(C.monthText).join(' ')])])}
async function shared(){let f=applied;if(!f){toast('분석 적용 후 공유할 수 있습니다.');return}const p=new URLSearchParams({from:C.monthText(f.from),to:C.monthText(f.to),sido:f.sido,gu:f.gu,dong:f.dong,q:f.q,area:f.area,exact:String(f.exact||''),min:String(f.min/10000||''),max:String(f.max/10000||''),unknown:f.unknown?'1':'0',broker:f.broker?'1':'0'});const url=new URL(location.href);url.search=p.toString();try{if(!navigator.clipboard)throw Error('clipboard unavailable');await navigator.clipboard.writeText(url.href);toast('분석 링크를 복사했습니다. 관심 단지 저장값은 공유하지 않습니다.')}catch{prompt('조회 조건 링크를 복사하세요.',url.href)}}
function initialSettings(){const p=new URLSearchParams(location.search);preset(6);for(const k of ['from','to'])if(/^\d{4}-\d{2}$/.test(p.get(k)||'')&&p.get(k)>=$(k).min&&p.get(k)<=$(k).max)$(k).value=p.get(k);try{C.range(parseMonth($('from').value),parseMonth($('to').value))}catch{preset(6)}
 $('q').value=(p.get('q')||'').slice(0,80);if(['all','small','mid','large'].includes(p.get('area')))$('area').value=p.get('area');for(const k of ['exact','min','max'])if(p.get(k)&&Number.isFinite(Number(p.get(k)))&&Number(p.get(k))>=0)$(k).value=p.get(k);$('unknown').checked=p.get('unknown')!=='0';$('broker').checked=p.get('broker')==='1';if($('exact').value||$('min').value||$('max').value||$('broker').checked||!$('unknown').checked)$('advanced').open=true;
 return Object.fromEntries(['sido','gu','dong'].map(k=>[k,(p.get(k)||'').slice(0,100)]))}
async function init(){busy(true);try{await getManifest();const initial=initialSettings();busy(false);await apply({initial})}catch(e){busy(false);err('데이터 목록을 읽을 수 없습니다: '+e.message);$('status').textContent='데이터 갱신 버튼으로 다시 시도하세요.'}}
$('theme').onclick=theme;themeButton();$('filter-form').onsubmit=e=>{e.preventDefault();apply()};
$('refresh').onclick=async()=>{if(running)return;if(!manifest){init();return}busy(true);try{cache.clear();await getManifest();busy(false);await apply()}catch(e){busy(false);err('갱신 실패: '+e.message)}};
$('reset').onclick=()=>{if(!manifest||running)return;preset(6);for(const k of ['sido','gu','dong','q','exact','min','max'])$(k).value='';$('area').value='all';$('unknown').checked=true;$('broker').checked=$('watchOnly').checked=false;regionOptions('','','');apply()};
document.querySelectorAll('[data-period]').forEach(b=>b.onclick=()=>{if(manifest)preset(Number(b.dataset.period))});
$('from').onchange=$('to').onchange=presetHighlight;$('sido').onchange=()=>regionOptions($('sido').value,'','');$('gu').onchange=()=>regionOptions($('sido').value,$('gu').value,'');
let suggestTimer;$('q').oninput=()=>{clearTimeout(suggestTimer);suggestTimer=setTimeout(suggestions,150)};$('dong').onchange=suggestions;
$('sort').onchange=()=>{limit=12;renderUnits()};$('more').onclick=()=>{limit+=12;renderUnits()};$('compare-clear').onclick=()=>{picks=[];store('realdash.lab.compare',picks);renderCompare();renderUnits()};
$('units').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.pick)togglePick(b.dataset.pick);else if(b.dataset.watch)toggleWatch(b.dataset.watch);else if(b.dataset.detail)detail(b.dataset.detail)});
$('compare').addEventListener('click',e=>{if(e.target.dataset.remove)togglePick(e.target.dataset.remove)});$('close-detail').onclick=()=>$('detail').close();$('share').onclick=shared;$('csv').onclick=monthlyCSV;$('units-csv').onclick=unitsCSV;
window.addEventListener('storage',e=>{if(e.key==='realdash.watch.v2'){const a=read(e.key,[]);watch=new Set(Array.isArray(a)?a.filter(x=>typeof x==='string').slice(0,30):[]);if(applied?.watch)apply();else if(applied)renderUnits()}});
init();
