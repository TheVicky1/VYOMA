const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const assert=require('node:assert/strict');
(async()=>{
 const browserPath=process.env.BROWSER_EXECUTABLE||(require('node:fs').existsSync('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')?'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome':undefined);
 const browser=await chromium.launch({headless:true,...(browserPath?{executablePath:browserPath}:{})});
 const page=await browser.newPage();const external=[];page.on('request',r=>{if(!r.url().startsWith(process.env.BROWSER_URL))external.push(r.url());});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 try{
 await page.goto(process.env.BROWSER_URL);await page.waitForFunction(()=>document.querySelector('#model-badge').textContent.includes('Monsoon'));
 await page.getByRole('button',{name:'Load Genuine Training Sample'}).click();
 await page.waitForFunction(()=>document.querySelector('#context-info').textContent.startsWith('Ready'));
 assert(!await page.locator('#context-info').textContent().then(x=>x.includes('2016')));
 await page.getByRole('button',{name:'Apply & Simulate Alternate'}).click();
 await page.waitForFunction(()=>document.querySelector('#context-info').textContent.includes('Forecast completed'));
 await page.locator('#preset-select').selectOption('arabian_monsoon_stall');
 await page.getByRole('button',{name:'Apply & Simulate Alternate'}).click();
 await page.waitForFunction(()=>!busy);
 assert((await page.locator('#context-info').textContent()).includes('Forecast completed'));
 assert.equal(await page.locator('#prime-stat').textContent(),await page.locator('#alt-stat').textContent());
 const displayed=await page.locator('#impact-p-cum').textContent();
 const actual=await page.evaluate(async()=>{const x=await api('/api/impact/rainfall',{scenario_id:'alt_current',compare_with_prime:true});return x.comparison.prime_cumulative_mm.toFixed(3)+' mm';});
 assert.equal(displayed,actual);
 await page.getByRole('button',{name:'Load Genuine Training Sample'}).click();
 await page.waitForFunction(()=>!busy);
 assert(await page.evaluate(()=>activeRolloutAlt===null));
 await page.locator('#horizon').fill('3');
 await page.locator('#input-file').setInputFiles('demo_inputs/sample_initial_state.json');
 await page.waitForFunction(()=>!busy&&activeRolloutPrime?.length===3);
 await page.locator('#preset-select').selectOption('custom');
 await page.getByRole('button',{name:'Preview intervention',exact:true}).click();
 await page.waitForFunction(()=>!busy&&document.querySelector('#delta-preview').textContent.includes('changed_cells'));
 await page.getByRole('button',{name:'Apply & Simulate Alternate'}).click();
 await page.waitForFunction(()=>!busy&&activeRolloutAlt?.length===3);
 const bundle=await page.evaluate(()=>api('/api/scenarios/export'));
 await page.locator('#replay-file').setInputFiles({name:'replay.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(bundle))});
 await page.waitForFunction(()=>!busy&&activeRolloutPrime?.length===3&&activeRolloutAlt===null);
 await page.getByRole('button',{name:'Rerun selected alternate',exact:true}).click();
 await page.waitForFunction(()=>!busy&&activeRolloutAlt?.length===3);
 assert((await page.locator('#context-info').textContent()).includes('New inference completed'));
 await page.locator('#wind-overlay').check();
 await page.locator('#channel-select').selectOption('4');
 assert((await page.locator('#map-legend').textContent()).includes('hPa'));
 const maxDelta=await page.evaluate(()=>Math.max(...subtractMatrices(activeRolloutAlt[currentDay][4],activeRolloutPrime[currentDay][4]).flat().map(v=>Math.abs(v/100))));
 if(maxDelta>0&&maxDelta<.01)assert((await page.locator('#diff-stat').textContent()).includes('e-'));
 assert.equal(await page.locator('#main-content').count(),1);
 if(process.env.BROWSER_EXPLORER_SCREENSHOT)await page.locator('#tab-explorer').screenshot({path:process.env.BROWSER_EXPLORER_SCREENSHOT});

 await page.locator('#input-file').setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from('{bad')});
 await page.waitForFunction(()=>!busy&&activeRolloutPrime===null);
 assert(!(await page.locator('#impact-p-cum').textContent()).includes(' mm'));
 await page.getByRole('button',{name:'Load Genuine Training Sample'}).click();
 await page.waitForFunction(()=>!busy&&activeRolloutPrime?.length===3);
 if(process.env.BROWSER_ENGINE_PID){
  process.kill(Number(process.env.BROWSER_ENGINE_PID),'SIGTERM');
  await page.getByRole('button',{name:'Apply & Simulate Alternate'}).click();
  await page.waitForFunction(()=>!busy&&document.querySelector('#context-info').textContent.includes('502'));
  assert(await page.evaluate(()=>activeRolloutAlt===null));
  assert(!(await page.locator('#impact-a-cum').textContent()).includes(' mm'));
 }
 await page.getByRole('button',{name:'Scientific Observatory',exact:true}).click();
 assert((await page.locator('#tab-observatory').textContent()).includes('recorded_validation'));
 await page.screenshot({path:process.env.BROWSER_SCREENSHOT,fullPage:false});
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert(await page.locator('#tab-observatory table tr').count()>1);
 console.log(JSON.stringify({browser:'Chrome headless',genuine_demo:true,change_preset_revision:true,shared_scales:true,prime_impact_label:true,cleared_stale_alternate:true,report_ingestion:true,json_upload:true,custom_preview:true,replay_import:true,imported_alternate_rerun:true,invalid_upload_recovery:true,offline_no_external_requests:true,readable_metrics_table:true,genuine_upstream_failure_clears_alternate:!!process.env.BROWSER_ENGINE_PID,page_errors:errors},null,2));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
