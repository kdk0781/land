const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const root=path.join(__dirname,'..'),context=vm.createContext({console,window:{},document:{addEventListener(){}},localStorage:{getItem(){return null}}});
vm.runInContext(fs.readFileSync(path.join(root,'js/script.js'),'utf8'),context);
function run(s){return vm.runInContext(s,context)}
assert.equal(run('median([1,2,3,4])'),2.5);
assert.equal(run('recomputeLoan(100000,6000,0,0,40,40,30,0,0)'),40000);
assert.equal(run('recomputeLoan(100000,6000,4,1,40,40,30,2500,0)'),0);
assert.equal(run('esc("<x> & \\"")'),'&lt;x&gt; &amp; &quot;');
const manifest=JSON.parse(fs.readFileSync(path.join(root,'manifest.json')));
let count=0;
for(const m of manifest.months){const obj=JSON.parse(fs.readFileSync(path.join(root,m.file)));context.fixture=obj;assert.equal(run('fixture.rows.map(r=>decode(r,fixture.source)).filter(Boolean).length'),m.count);count+=m.count;}
assert.equal(count,manifest.total);
context.fixtureRows=[['서울','구','동','단지',84.91,2,202601,1,10000,0,false,'중개거래','','1',0],['서울','구','동','단지',84.91,2,202601,2,11000,0,false,'중개거래','','1',0],['서울','구','동','단지',84.91,2,202601,2,12000,0,false,'중개거래','','1',0],['서울','구','동','단지',84.91,2,202601,3,8000,0,false,'중개거래','','1',0],['서울','구','동','단지',84.91,2,202601,4,99999,0,true,'중개거래','','1',0]];
assert.equal(run('momentum(fixtureRows.map(r=>decode(r,"molit"))).filter(x=>x.change>0).length'),2);
assert.equal(run('momentum(fixtureRows.map(r=>decode(r,"molit"))).filter(x=>x.change<=-5).length'),1);
console.log('Frontend unit checks passed; decoded '+count+' source rows.');
