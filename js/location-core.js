(function(root,factory){const a=factory();if(typeof module==='object'&&module.exports)module.exports=a;else root.LocationInsight=a})(globalThis,function(){
'use strict';
const kinds={rail:'철도·지하철',bus:'버스 정류장',school:'학교',life:'생활 편의',medical:'의료',park:'공원'};
const coords=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&a>=32.8&&a<=39&&b>=124&&b<=132;
function distance(a,b,c,d){const rad=Math.PI/180,x=Math.sin((c-a)*rad/2)**2+Math.cos(a*rad)*Math.cos(c*rad)*Math.sin((d-b)*rad/2)**2;return 12742000*Math.asin(Math.min(1,Math.sqrt(x)))}
function tiles(a,b,r){const y=r/110000,x=r/(110000*Math.cos(a*Math.PI/180)),out=[];for(let i=Math.floor((a-y)*10);i<=Math.floor((a+y)*10);i++)for(let j=Math.floor((b-x)*10);j<=Math.floor((b+x)*10);j++)out.push(i+'_'+j);return out}
function ring(x,y,pts){let inside=false;for(let i=0,j=pts.length-1;i<pts.length;j=i++){const [a,b]=pts[i],[c,d]=pts[j];if((b>y)!==(d>y)&&x<(c-a)*(y-b)/(d-b)+a)inside=!inside}return inside}
function contains(g,a,b){const p=g.type==='Polygon'?[g.coordinates]:g.type==='MultiPolygon'?g.coordinates:[];return p.some(r=>ring(b,a,r[0])&&!r.slice(1).some(h=>ring(b,a,h)))}
function nearest(rows,a,b,r){return [...new Map(rows.map(v=>[v.id,v])).values()].filter(v=>coords(v.lat,v.lon)).map(v=>({...v,meters:distance(a,b,v.lat,v.lon)})).filter(v=>v.meters<=r).sort((x,y)=>x.meters-y.meters)}
function score(results,weights,r){let n=0,d=0,available=0,requested=0;for(const k of Object.keys(kinds)){const w=Number(weights[k]);if(!(w>0))continue;requested+=w;if(!Array.isArray(results[k]))continue;available+=w;const best=results[k][0];n+=w*(best?Math.max(0,100*(1-best.meters/r)):0);d+=w}return {value:d?Math.round(n/d):null,coverage:requested?Math.round(100*available/requested):0}}
return {kinds,coords,distance,tiles,contains,nearest,score}
});
