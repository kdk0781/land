/* Optional enhancement of existing v2.1 dashboard; no changes to its data loader. */
document.addEventListener('DOMContentLoaded',()=>{
 const by=id=>document.getElementById(id);
 function monthValue(idx){return Math.floor(idx/12)+'-'+String(idx%12+1).padStart(2,'0')}
 function range(n){
  const end=by('date-to');if(!end?.max)return;
  const latest=typeof manifest!=='undefined'&&manifest?.months?.length?String(manifest.months.at(-1).month).replace(/^(\d{4})(\d{2})$/,'$1-$2'):end.max;
  const [y,m]=latest.split('-').map(Number),start=monthValue(y*12+m-1-(n-1));
  by('date-from').value=start<by('date-from').min?by('date-from').min:start;end.value=latest;end.dispatchEvent(new Event('change'));
 }
 by('lab-six')?.addEventListener('click',()=>range(6));by('lab-year')?.addEventListener('click',()=>range(12));
 function update(){
  const p=new URLSearchParams(),map={'date-from':'from','date-to':'to','sido-select':'sido','gu-select':'gu','dong-select':'dong','search-input':'q','area-select':'area'};
  let n=0;
  for(const [id,key] of Object.entries(map)){const value=by(id)?.value;if(value&&value!=='all'){p.set(key,value);if(!['from','to'].includes(key))n++}}
  const target=by('lab-scope');if(target)target.href='js/lab.html?'+p.toString();
  if(by('lab-filter-count'))by('lab-filter-count').textContent=n?'적용 필터 '+n+'개':'전체 지역 · 전체 면적';
 }
 for(const id of ['date-from','date-to','sido-select','gu-select','dong-select','search-input','area-select']){by(id)?.addEventListener('change',update);by(id)?.addEventListener('input',update)}
 by('lab-scope')?.addEventListener('click',update);
 by('lab-clear')?.addEventListener('click',()=>{for(const id of ['sido-select','gu-select','dong-select','area-select'])if(by(id))by(id).value='all';if(by('search-input'))by('search-input').value='';by('sido-select')?.dispatchEvent(new Event('change'));update()});
 if(typeof MutationObserver==='function'&&by('total-count'))new MutationObserver(update).observe(by('total-count'),{childList:true,characterData:true,subtree:true});
 update();
});
