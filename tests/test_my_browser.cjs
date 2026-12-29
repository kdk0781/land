// Optional local integration test: node tests/test_my_browser.cjs
// requires Playwright and Chromium (not required for GitHub Actions).
const {chromium}=require('playwright'),http=require('node:http'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict'),A=require('../js/apt-core');
const root=path.resolve(__dirname,'..'),assets=new Map(),ids=['a','b','c','d'].map(x=>x.repeat(24)),area=84.95;
function fixture(price){
 const entries=[],buckets={};assets.clear();
 ids.forEach((id,i)=>{const d={sales:[1,2,3].map(day=>[202612,day,area,i?100000+i*1000:price,5,0,'중개거래']),rents:[[202612,area,60000,5]]};const data=Buffer.from(JSON.stringify({schema:1,units:{[id]:d}})),b=A.bucket(id),f='detail-'+b+'-'+crypto.createHash('sha256').update(data).digest('hex').slice(0,16)+'.json';buckets[b]=f;assets.set('/apt-index/'+f,data);entries.push([id,'서울','중랑구','상봉동','테스트단지'+i,String(i+1),3,5,[area]])});
 assets.set('/apt-index/catalog.json',Buffer.from(JSON.stringify({schema:1,total:entries.length,entries,buckets,months:[[202611,'molit',true,true,'nov'],[202612,'molit',true,true,String(price)]]})));
}
fixture(90000);
const server=http.createServer((req,res)=>{const name=new URL(req.url,'http://localhost').pathname;if(assets.has(name)){res.setHeader('Content-Type','application/json');res.end(assets.get(name));return}const p=path.resolve(root,'.'+name);if(!p.startsWith(root+path.sep)||!fs.existsSync(p)||!fs.statSync(p).isFile()){res.statusCode=404;res.end();return}res.setHeader('Content-Type',p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':p.endsWith('.html')?'text/html':'application/octet-stream');res.end(fs.readFileSync(p))});
(async()=>{await new Promise(r=>server.listen(0,'127.0.0.1',r));const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',headless:true,args:['--no-sandbox']});try{
 const page=await browser.newPage({viewport:{width:1440,height:900},acceptDownloads:true});const errors=[];page.on('pageerror',e=>errors.push(e.message));const base='http://127.0.0.1:'+server.address().port+'/js/';
 await page.goto(base+'apt.html');await page.locator('.ai-pick').first().click();await page.locator('#detail').waitFor({state:'visible'});await page.locator('#my-save').click();assert.match(await page.locator('#my-save').innerText(),/관심 해제/);await page.locator('#my-open').click();await page.waitForFunction(()=>!document.getElementById('mi-print').disabled);
 assert.equal(await page.locator('#mi-count').innerText(),'1');assert.equal(await page.locator('#mi-recent-count').innerText(),'1');assert.match(await page.locator('#mi-benchmark').innerText(),/비교 기준보다 낮음/);assert.match(await page.locator('#mi-report').innerText(),/테스트단지0/);
 await page.locator('#mi-office').fill('테스트 공인중개사');assert.match(await page.locator('#mi-report').innerText(),/테스트 공인중개사/);
 const dl=page.waitForEvent('download');await page.locator('#mi-csv').click();assert.match((await dl).suggestedFilename(),/\.csv$/);
 await page.emulateMedia({media:'print'});assert.equal(await page.locator('.mi-layout').isVisible(),false);assert.equal(await page.locator('#mi-report').isVisible(),true);const pdf=await page.pdf({format:'A4'});assert.ok(pdf.length>1000);await page.emulateMedia({media:'screen'});
 fixture(95000);await page.locator('#mi-refresh').click();await page.waitForFunction(()=>document.getElementById('mi-alert-count').textContent==='1');assert.match(await page.locator('#mi-alerts').innerText(),/\+5\.6%/);
 await page.reload();await page.waitForFunction(()=>!document.getElementById('mi-refresh').disabled);assert.equal(await page.locator('#mi-count').innerText(),'1');assert.equal(await page.locator('#mi-alert-count').innerText(),'1');
 await page.locator('#mi-query').fill('테스트단지1');await page.locator('#mi-results button').first().click();await page.locator('#mi-run').click();await page.waitForFunction(()=>!document.getElementById('mi-print').disabled);assert.match(await page.locator('#mi-report').innerText(),/테스트단지1/);
 for(const w of [360,390,768,1024,1440]){await page.setViewportSize({width:w,height:800});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'horizontal overflow '+w)}
 assert.deepEqual(errors,[]);console.log('Browser PASS: APT→MY favorite/history, comparison, report PDF/CSV, updated catalog alert, reload persistence, search, 360–1440px layout');
 }finally{await browser.close();server.close()}})().catch(e=>{console.error(e);server.close();process.exit(1)});
