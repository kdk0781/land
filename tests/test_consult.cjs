const assert=require('node:assert/strict'),C=require('../js/consult-core');
const months=[[202610,'molit',true,true,'x'],[202611,'molit',true,true,'y']];
const sales=[10000,11000,12000,13000,14000].map((v,i)=>[202611,i+1,84.95,v,5,0,'중개거래']);
sales.push([202611,6,84.95,99999,5,1,'중개거래'],[202611,7,84.95,99999,5,0,'직거래'],[202611,8,84.95,99999,5,2,'중개거래'],[202611,9,85,99999,5,0,'중개거래'],[202611,10,84.95,99999,5,0,'']);
const d={sales,rents:[[202611,84.95,9000,3],[202611,84.95,10000,1]]};
let r=C.analyze(d,84.95,202610,202611,months,true,12600);
assert.deepEqual(r.reference,{low:11000,high:13000,median:12000});assert.equal(r.n,5);assert.equal(r.excluded,4);assert.ok(Math.abs(r.delta-5)<1e-10);assert.ok(Math.abs(r.risk.ratio-9250/12000*100)<1e-10);assert.equal(r.risk.sales,5);assert.equal(r.risk.rents,4);assert.equal(r.weight,100);assert.ok(r.score>=0&&r.score<=100);
assert.equal(C.analyze(d,84.95,202610,202611,months,true).weight,80);
for(const known of [false,true]){const m=known?[[202610,'molit',false,true,'x'],months[1]]:months;const a=C.analyze(d,84.95,202610,202611,m,known);assert.equal(a.reference,null);assert.equal(a.score,null);assert.equal(a.risk,null)}
assert.equal(C.analyze({...d,sales:sales.slice(0,4)},84.95,202610,202611,months,true).reference,null);
assert.equal(C.analyze(d,84.95,202610,202611,[[202610,'molit',true,false,'x'],months[1]],true).risk,null);
assert.deepEqual(C.range(202512,202602),[202512,202601,202602]);assert.throws(()=>C.range(202513,202602));
const x={price:75000,cash:30000,loan:45000,tax:1000,broker:300,other:200,interest:0,years:30};
let cost=C.purchase(x);assert.equal(cost.total,76500);assert.equal(cost.required,31500);assert.equal(cost.gap,1500);assert.equal(cost.monthly,125);assert.ok(Math.abs(C.purchase({...x,interest:4}).monthly-214.8376)<.01);assert.equal(C.purchase({...x,loan:0,years:0}).monthly,0);
for(const change of [{price:0},{tax:null},{loan:80000},{interest:-1},{years:0},{cash:Infinity}])assert.throws(()=>C.purchase({...x,...change}));
const p={id:'a'.repeat(24),area:84.95,from:202610,to:202611,budget:80000,note:'PRIVATE',cash:1};const url=C.publicParams(p);assert.equal([...new URLSearchParams(url).keys()].join(','),'id,area,from,to');assert.throws(()=>C.publicParams({...p,id:'<script>'}));
let v=null;const store={getItem:()=>v,setItem:(k,s)=>v=s};const item={...p,key:'c-abcdefgh',stage:'검토',purpose:'실거주',at:1};C.saveCases(store,[item]);assert.equal(C.readCases(store)[0].budget,80000);assert.ok(!v.includes('PRIVATE'));assert.ok(!v.includes('cash'));C.saveCases(store,[]);assert.equal(C.readCases(store).length,0);v='{"bad":true}';assert.deepEqual(C.readCases(store),[]);assert.match(C.csv([['=cmd','한글']]),/"'=cmd"/);
console.log('CONSULT CORE: price quartiles, exclusions, coverage gates, weighted rent, financing, privacy/share, local cases PASS');
// Static navigation and deploy gate regression: all public pages expose the new route.
const fs=require('node:fs');
for(const name of ['index.html','404.html','js/signal.html','js/lab.html','js/apt.html','js/my.html','js/map.html','js/match.html','js/consult.html']){
 const html=fs.readFileSync(name,'utf8'),ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
 assert.equal(new Set(ids).size,ids.length,name+' duplicate id');
 assert.match(html,/data-suite-page="consult" href="(?:js\/)?consult\.html"/);
 assert.match(html,/href="(?:js\/)?consult\.html">SMART CONSULT<\/a>/);
}
for(const f of ['js/apt-ui.js','js/map-ui.js','js/my-ui.js','js/match-ui.js'])assert.match(fs.readFileSync(f,'utf8'),/consult\.html/);
for(const f of ['js/consult.html','js/consult-core.js','js/consult-ui.js','css/consult.css'])assert.ok(fs.readFileSync('deploy_guard.py','utf8').includes("'"+f+"'"));
console.log('CONSULT regression: public menu, deep links, unique DOM IDs, deployment allowlist PASS');
