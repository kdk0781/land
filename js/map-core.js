/* Read-only market map. Representative province positions, not complex coordinates. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.MapIntel=api})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
const places={
 '서울특별시':['서울',37.5665,126.978,36,16],
 '인천광역시':['인천',37.4563,126.705,16,28],
 '경기도':['경기',37.28,127.01,53,27],
 '강원특별자치도':['강원',37.75,128.30,77,17],
 '충청북도':['충북',36.75,127.85,52,39],
 '충청남도':['충남',36.52,126.75,19,39],
 '세종특별자치시':['세종',36.48,127.29,20,51],
 '대전광역시':['대전',36.35,127.38,45,51],
 '전북특별자치도':['전북',35.82,127.15,23,63],
 '전라남도':['전남',34.84,126.85,34,81],
 '광주광역시':['광주',35.16,126.85,13,73],
 '경상북도':['경북',36.45,128.65,78,39],
 '대구광역시':['대구',35.87,128.60,69,51],
 '경상남도':['경남',35.32,128.22,49,65],
 '울산광역시':['울산',35.54,129.31,85,62],
 '부산광역시':['부산',35.18,129.08,78,75],
 '제주특별자치도':['제주',33.49,126.53,33,93]
};
const aliases={'서울':'서울특별시','인천':'인천광역시','경기':'경기도','강원도':'강원특별자치도','전라북도':'전북특별자치도','제주도':'제주특별자치도','세종시':'세종특별자치시'};
const loc=s=>places[s]||places[aliases[s]];
const z=6,W=320,H=370;
function world(lat,lon){let r=lat*Math.PI/180,k=256*2**z;return [(lon+180)/360*k,(1-Math.asinh(Math.tan(r))/Math.PI)/2*k]}
const center=world(36,127.75),left=center[0]-W/2,top=center[1]-H/2;
function position(p){const [x,y]=world(p[1],p[2]);return [(x-left)/W*100,(y-top)/H*100]}
function tiles(){let a=[];for(let x=Math.floor(left/256);x*256<left+W;x++)for(let y=Math.floor(top/256);y*256<top+H;y++)a.push({z,x,y,left:(x*256-left)/W*100,top:(y*256-top)/H*100,width:256/W*100,height:256/H*100});return a}
function metric(c,k){if(k==='rentRatio'){const a=c.trade,b=c.rent;return {value:a.ok&&b.ok&&a.a.value>0?b.a.value/a.a.value*100:null,reason:a.ok?b.reason||'':a.reason||'',side:a}}const side=k.startsWith('rent')?c.rent:c.trade;return {value:side.ok?(k.endsWith('Volume')?side.volume:side.price):null,reason:side.ok?'':side.reason,side}}
function tone(v,k){if(k==='rentRatio')return !Number.isFinite(v)?'pending':v>=80?'up':v<60?'down':'flat';const t=k.endsWith('Volume')?10:2;if(!Number.isFinite(v))return 'pending';return v>=t?'up':v<=-t?'down':'flat'}
function chooseArea(areas){return areas.reduce((a,b)=>Math.abs(a-84.95)<=Math.abs(b-84.95)?a:b)}
function searchLink(e){return 'https://map.kakao.com/?q='+encodeURIComponent([e.sido,e.gu,e.dong,e.address,e.name].filter(Boolean).join(' '))}
function aptLink(e,area,from,to){return 'apt.html?'+new URLSearchParams({id:e.id,area,from,to}).toString()}
function marketLink(s,g,area,n){return 'lab.html?'+new URLSearchParams({mi_sido:s,mi_gu:g,mi_area:area,mi_period:n}).toString()+'#market-intelligence'}
function createMarketLoader(C,{fetcher=(...args)=>fetch(...args),cryptoProvider=globalThis.crypto,rawBase='https://raw.githubusercontent.com/kdk0781/land/'}={}){
 const re=/^[0-9a-f]{64}$/,commit=/^[0-9a-f]{40}$/,path='apt-index/market.json',parse=b=>JSON.parse(new TextDecoder().decode(b)),req=(v,m)=>{if(!v)throw Error(m)};
 async function bytes(url,immutable=false){const res=await fetcher(url,{cache:immutable?'default':'no-store',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(30000)});req(res.ok,'HTTP '+res.status);const b=await res.arrayBuffer();req(b.byteLength>0&&b.byteLength<=32*1024*1024,'자료 크기 오류');return b}
 async function hash(b){req(cryptoProvider?.subtle,'SHA-256 미지원');return [...new Uint8Array(await cryptoProvider.subtle.digest('SHA-256',b))].map(x=>x.toString(16).padStart(2,'0')).join('')}
 return async function load(){
  const q='?map='+Date.now(),mr=await bytes('../manifest.json'+q),m=parse(mr),ms=await hash(mr);
  async function accept(b,sha,cs,source){req(await hash(b)===sha,'시장 해시 불일치');const p=parse(b);req(p.manifestSha===ms&&p.catalogSha===cs,'시장 원본 불일치');return {data:C.prepare(p,m),months:p.months,source,manifestSha:ms,catalogSha:cs}}
  try{
   const mark=parse(await bytes('../deploy_status.json'+q)),r=mark.files?.[path],cs=mark.files?.['apt-index/catalog.json']?.sha256;
   req(mark.schema===1&&mark.state==='artifact-verified'&&mark.version==='3.1'&&mark.files?.['manifest.json']?.sha256===ms&&re.test(r?.sha256)&&re.test(cs),'배포 식별 자료 불일치');
   const b=await bytes('../'+path+q);req(b.byteLength===r.bytes,'시장 자료 크기 불일치');return await accept(b,r.sha256,cs,'Pages 공개 경로');
  }catch(main){
   const r=parse(await bytes(rawBase+'realdash-index/release.json'+q));req(r.schema===1&&r.kind==='realdash-index'&&r.manifestSha===ms&&commit.test(r.commit)&&re.test(r.marketSha)&&re.test(r.catalogSha),'본 경로 '+main.message+' / 일치하는 복구본 없음');
   return accept(await bytes(rawBase+r.commit+'/'+path,true),r.marketSha,r.catalogSha,'독립 복구 경로');
  }
 }
}
return {places,loc,position,tiles,metric,tone,chooseArea,searchLink,aptLink,marketLink,createMarketLoader};
});
