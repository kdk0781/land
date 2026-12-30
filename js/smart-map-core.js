(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.SmartMap=api})(globalThis,function(){
'use strict';
const aliases={서울:'서울특별시',부산:'부산광역시',대구:'대구광역시',인천:'인천광역시',광주:'광주광역시',대전:'대전광역시',울산:'울산광역시',세종:'세종특별자치시',경기:'경기도',강원:'강원특별자치도',강원도:'강원특별자치도',충북:'충청북도',충남:'충청남도',전북:'전북특별자치도',전라북도:'전북특별자치도',전남:'전라남도',경북:'경상북도',경남:'경상남도',제주:'제주특별자치도',제주도:'제주특별자치도'};
const project=([x,y])=>[(x-123)*100,(40-y)*125];
function geometry(f){let d=[],box=[Infinity,Infinity,-Infinity,-Infinity];if(!Array.isArray(f.polygons)||!f.polygons.length)throw Error('경계 없음');
 for(const poly of f.polygons)for(const ring of poly){if(ring.length<4)throw Error('경계 링 오류');const pts=ring.map(p=>{if(!Array.isArray(p)||p.length!==2||!p.every(Number.isFinite)||p[0]<=123||p[0]>=133||p[1]<=32||p[1]>=40)throw Error('좌표 오류');const [x,y]=project(p);box=[Math.min(box[0],x),Math.min(box[1],y),Math.max(box[2],x),Math.max(box[3],y)];return x.toFixed(3)+' '+y.toFixed(3)});d.push('M'+pts.join('L')+'Z')}
 if(!d.length)throw Error('경계 없음');return {d:d.join(''),box}}
function fit(boxes){const b=boxes.reduce((a,b)=>[Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[2],b[2]),Math.max(a[3],b[3])],[Infinity,Infinity,-Infinity,-Infinity]);if(!b.every(Number.isFinite))return [0,0,1000,1000];let w=Math.max(3,(b[2]-b[0])*1.12),h=Math.max(3,(b[3]-b[1])*1.12);if(w/h<.865)w=h*.865;else h=w/.865;return [(b[0]+b[2]-w)/2,(b[1]+b[3]-h)/2,w,h]}
function zoom(v,f){const w=Math.min(1500,Math.max(3,v[2]*f)),h=v[3]*w/v[2];return [v[0]+(v[2]-w)/2,v[1]+(v[3]-h)/2,w,h]}
function canonical(x){let p=String(x||'').trim().split(/\s+/);p[0]=aliases[p[0]]||p[0];return p.join('').replace(/번지$/,'')}
function address(e){return e?.sido&&(e.gu||e.sido==='세종특별자치시')&&e.dong&&/^(산\s*)?\d+(?:-\d+)?(?:번지)?$/.test(String(e.address||'').trim())?[e.sido,e.gu,e.dong,e.address].filter(Boolean).join(' '):''}
function matchAddress(query,rows){if(!query||!Array.isArray(rows))return null;const found=new Map();for(const r of rows){if(canonical(r.address?.address_name)!==canonical(query))continue;const lat=Number(r.y),lon=Number(r.x);if(lat>32&&lat<40&&lon>123&&lon<133)found.set(lat+','+lon,{lat,lon})}return found.size===1?[...found.values()][0]:null}
function placeQuery(e){return e?.sido&&e.gu&&e.dong&&e.name?[e.sido,e.gu,e.dong,e.name].join(' '):''}
function matchPlace(e,rows){if(!placeQuery(e)||!Array.isArray(rows))return null;const found=new Map(),name=String(e.name).replace(/\s+/g,''),prefix=canonical([e.sido,e.gu,e.dong].join(' '));for(const r of rows){if(String(r.place_name||'').replace(/\s+/g,'')!==name||!String(r.category_name||'').split('>').some(x=>x.trim()==='아파트'))continue;const a=canonical(r.address_name);if(!a.startsWith(prefix)||!/^\d|^산\d/.test(a.slice(prefix.length)))continue;const lat=Number(r.y),lon=Number(r.x);if(lat>32&&lat<40&&lon>123&&lon<133)found.set(lat+','+lon,{lat,lon,kind:'place'})}return found.size===1?[...found.values()][0]:null}
function distance(a,b){const rad=Math.PI/180,dy=(b.lat-a.lat)*rad,dx=(b.lon-a.lon)*rad;const h=Math.sin(dy/2)**2+Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin(dx/2)**2;return 6371*2*Math.asin(Math.min(1,Math.sqrt(h)))}
function peerArea(e,a){return (e.areas||[]).filter(x=>Number.isFinite(x)&&Math.abs(x-a)<=2).sort((x,y)=>Math.abs(x-a)-Math.abs(y-a)||x-y)[0]}
function nearCandidates(entries,e,area,limit=20){return entries.filter(x=>x.id!==e.id&&x.sido===e.sido&&x.gu===e.gu&&(address(x)||placeQuery(x))&&peerArea(x,area)!==undefined).sort((a,b)=>Number(b.dong===e.dong)-Number(a.dong===e.dong)||(b.sales+b.rents)-(a.sales+a.rents)||a.id.localeCompare(b.id)).slice(0,limit)}
function rentMean(t){let n=0,v=0;for(const r of t)if(Number.isFinite(r.rent)&&r.rentCount>0){n+=r.rentCount;v+=r.rent*r.rentCount}return n?v/n:null}
return {project,geometry,fit,zoom,address,matchAddress,placeQuery,matchPlace,distance,peerArea,nearCandidates,rentMean};
});
