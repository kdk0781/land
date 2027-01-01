(function(root){
  'use strict';
  const month=/^20\d\d-(?:0[1-9]|1[0-2])$/;
  function count(txt){
    const a=String(txt||'').match(/\d[\d,]*\s*\/\s*\d[\d,]*/g);
    if(!a||(/보유/.test(txt)&&a.length===1))return null;
    const [n,d]=a[a.length-1].replace(/,/g,'').split('/').map(Number);
    return Number.isInteger(n)&&Number.isInteger(d)&&d>0&&n>=0&&n<=d?[n,d]:null;
  }
  function kstMonth(now=new Date()){
    return new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit'}).format(now);
  }
  function next(m){let [y,n]=m.split('-').map(Number);if(++n===13){y++;n=1}return y+'-'+String(n).padStart(2,'0')}
  function summarize(coverage,verified,current,start='2025-04'){
    const past=[],fresh=[];let pastIncomplete=false,freshIncomplete=false;
    for(let m=start;m<=current;m=next(m)){
      const c=coverage[m],v=verified[m];
      const a=c&&v&&[...c,...v].every(Boolean)&&[...c,...v].every(t=>t[1]===c[0][1]);
      if(!a){if(m===current)freshIncomplete=true;else pastIncomplete=true;continue}
      (m===current?fresh:past).push({m,values:[c[0],c[1],v[0],v[1]]});
    }
    const aggregate=list=>list.length?Array.from({length:4},(_,i)=>list.reduce((acc,x)=>[acc[0]+x.values[i][0],acc[1]+x.values[i][1]],[0,0])):null;
    return {past:aggregate(past),fresh:aggregate(fresh),pastMonths:past.length,incomplete:pastIncomplete||freshIncomplete,pastIncomplete,freshIncomplete,needs:past.filter(x=>x.values.some(t=>t[0]!==t[1])).map(x=>x.m)};
  }
  if(typeof module!=='undefined')module.exports={count,kstMonth,summarize};
  if(!root.document)return;
  const doc=root.document,host=doc.getElementById('new-month-guard'),health=doc.getElementById('health-table'),integrity=doc.getElementById('integrity-panel');
  if(!host||!health||!integrity)return;
  const names=['매매 수집','전세 수집','매매 검증','전세 검증'];
  function read(rows,i){
    const out={};
    for(const row of rows){
      const cells=row.querySelectorAll('td'),m=cells[0]?.textContent.trim();
      if(month.test(m||''))out[m]=[count(cells[i]?.textContent),count(cells[i+1]?.textContent)];
    }
    return out;
  }
  const el=(tag,t,cl)=>{const n=doc.createElement(tag);n.textContent=t;if(cl)n.className=cl;return n};
  function render(){
    const c=read(health.querySelectorAll('tr'),2),v=read(integrity.querySelectorAll('tr'),1);
    const current=kstMonth(),s=summarize(c,v,current);
    host.replaceChildren(el('h3','NEW MONTH GUARD · 기간별 수집·검증'));
    const grid=el('div','','rd-month-grid');
    for(const [title,values,missing] of [['이전 '+s.pastMonths+'개월',s.past,s.pastIncomplete],[current+' 신규 월',s.fresh,s.freshIncomplete]]){
      const card=el('article','','rd-month-card');card.append(el('h4',title));
      if(missing||!values){card.append(el('p','월별 자료 확인 중 또는 일부 월 미확인','muted'));grid.append(card);continue}
      values.forEach(([n,d],i)=>{const pct=n===d?'100':(100*n/d).toFixed(2);card.append(el('p',names[i]+' '+pct+'% · '+n.toLocaleString('ko-KR')+' / '+d.toLocaleString('ko-KR'),n===d?'rd-month-complete':'rd-month-pending'))});grid.append(card);
    }
    host.append(grid,el('p',s.pastIncomplete?'이전 월 일부 확인 전':s.needs.length?'이전 월 복구 필요: '+s.needs.join(', '):'이전 모든 월의 수집 및 원본 검증 완료','note'),el('p','신규 월은 신고 시차와 거래 0건 확인 대기가 있을 수 있습니다. 기존 전국 검증 기준은 완화하지 않습니다.','muted'));
  }
  let queued=false;const refresh=()=>{if(!queued){queued=true;queueMicrotask(()=>{queued=false;render()})}};
  const watch=new MutationObserver(refresh);
  for(const t of [health,integrity])watch.observe(t,{childList:true,subtree:true,characterData:true});
  refresh();
})(typeof window!=='undefined'?window:globalThis);
