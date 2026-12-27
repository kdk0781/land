const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'..'),read=p=>fs.readFileSync(path.join(root,p),'utf8');
const html=read('js/signal.html'),script=read('js/signal-ui.js'),css=read('css/suite.css');
assert.equal((html.match(/id="region-title"/g)||[]).length,1);
assert.match(css,/data-view=signal\] #data-guard/);assert.match(css,/data-view=guard\] #report/);assert.match(css,/data-view=guard\] #signal-controls/);
const nodes=Object.fromEntries(['view-title','view-subtitle'].map(k=>[k,{}]));
let health=0,run=0;const ctx=vm.createContext({location:{hash:'#data-guard'},document:{documentElement:{dataset:{view:'signal'}}},$:id=>nodes[id],manifest:{},busy:false,result:null,health:()=>health++,run:()=>run++});
vm.runInContext(script.slice(script.indexOf('function syncView()'),script.indexOf("window.addEventListener('hashchange',syncView)")),ctx);
vm.runInContext('syncView()',ctx);assert.equal(ctx.document.documentElement.dataset.view,'guard');assert.equal(nodes['view-title'].textContent,'DATA GUARD');assert.equal(health,1);assert.equal(run,0);
ctx.location.hash='';vm.runInContext('syncView()',ctx);assert.equal(ctx.document.documentElement.dataset.view,'signal');assert.equal(nodes['view-title'].textContent,'LAND SIGNAL');assert.equal(run,1);
for(const f of ['index.html','js/signal.html','js/lab.html']){
 const t=read(f);assert.equal((t.match(/class="rd-common-footer"/g)||[]).length,1,f);assert.match(t,/data-rd-top/);assert.match(t,/ico\/favicon\.ico/);assert.match(t,/suite\.css\?v=2\.6\.3/);assert.match(t,/DATA GUARD/);assert.match(t,/MARKET LAB/);
}
assert.match(read('js/suite.js'),/window\.scrollTo\(\{top:0/);assert.match(css,/max-width:720px/);
console.log('DATA GUARD route separation, shared footer, navigation, icon paths, responsive CSS: PASS');
