/* Genuine-model UI acceptance for the judge-facing offline geographic explorer. */
const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const assert=require('node:assert/strict');
const fs=require('node:fs');
(async()=>{
 const executablePath=process.env.BROWSER_EXECUTABLE||(fs.existsSync('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')?'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome':undefined);
 const browser=await chromium.launch({headless:true,...(executablePath?{executablePath}:{})});
 const page=await browser.newPage({viewport:{width:1440,height:950}});
 const errors=[],external=[],requests=[];
 page.on('pageerror',error=>errors.push(error.message));
 page.on('request',request=>{
  if(new URL(request.url()).origin!==new URL(process.env.BROWSER_URL).origin)external.push(request.url());
  if(request.url().endsWith('/api/impact/rainfall'))requests.push(JSON.parse(request.postData()));
 });
 const idle=()=>page.waitForFunction(()=>!busy);
 const load=async()=>{await page.getByRole('button',{name:'Load sample forecast',exact:true}).click();await page.waitForFunction(()=>!busy&&!!activeRolloutPrime);};
 const nav=async name=>page.locator('.main-nav').getByRole('button',{name,exact:false}).click();
 const closeData=async()=>{if(await page.locator('#data-dialog').evaluate(element=>element.open))await page.locator('#data-dialog').getByRole('button',{name:'Done',exact:true}).click();};
 try{
  await page.goto(process.env.BROWSER_URL,{waitUntil:'networkidle'});
  await page.waitForFunction(()=>geography?.features.some(f=>f.properties.code==='IND'));
  await page.waitForFunction(()=>satelliteSurface&&terrainSurface&&climateSurface);
  assert.deepEqual(await page.evaluate(()=>[satelliteSurface.naturalWidth,satelliteSurface.naturalHeight,climateSurface.width,climateSurface.height]),[2160,1920,4320,3840]);
  assert(await page.locator('#canvas-main').evaluate(canvas=>{const r=canvas.getBoundingClientRect(),p=canvas.parentElement.getBoundingClientRect();return Math.abs(r.width-p.width)<1&&Math.abs(r.height-p.height)<1;}),'Map must fill its viewport');
  assert(await page.getByRole('button',{name:'Zoom out',exact:true}).isDisabled());
  await page.locator('#surface-select').selectOption('climate');
  assert(await page.locator('#climate-key').isVisible());
  assert((await page.locator('#surface-note').textContent()).includes('1991–2020'));
  await page.locator('#surface-select').selectOption('satellite');
  assert(await page.getByRole('button',{name:'Run what-if',exact:true}).isDisabled());
  assert.equal(await page.locator('#map-empty').isVisible(),true);
  assert.equal(await page.locator('#main-content').count(),1);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  await load();
  const drySummary=await page.evaluate(()=>{const savedPrime=activeRolloutPrime,savedAlt=activeRolloutAlt;try{activeRolloutPrime=[Array.from({length:6},()=>Array.from({length:32},()=>Array(36).fill(0)))];activeRolloutAlt=null;return computeExtremeDeluge(100);}finally{activeRolloutPrime=savedPrime;activeRolloutAlt=savedAlt;}});
  assert.equal(drySummary.prime.cells,0);assert.equal(drySummary.prime.peak,0);assert.equal(drySummary.prime.lat,null);assert.equal(drySummary.prime.lon,null,'A dry domain must not invent a hotspot at 0,0');
  const originalCell=await page.evaluate(()=>activeRolloutPrime[0][1][16][14]);
  await page.locator('#surface-select').selectOption('terrain');
  await page.locator('#weather-opacity').fill('0');
  assert.equal(await page.locator('#weather-opacity-value').textContent(),'0%');
  await page.locator('#surface-select').selectOption('climate');
  assert.equal(await page.evaluate(()=>activeRolloutPrime[0][1][16][14]),originalCell,'Reference layers must not modify model output');
  await page.locator('#surface-select').selectOption('satellite');
  await page.locator('#weather-opacity').fill('60');
  const fixture=JSON.parse(fs.readFileSync('demo_inputs/sample_initial_state.json','utf8'));
  for(const date of fixture.provenance.dates)assert((await page.locator('#input-summary').textContent()).includes(date));
  const dayBefore=await page.evaluate(()=>currentDay);await page.getByRole('button',{name:'Play forecast',exact:true}).click();await page.waitForFunction(day=>currentDay>day,dayBefore);await page.getByRole('button',{name:'Pause forecast',exact:true}).click();assert.equal(await page.evaluate(()=>playback===null),true);
  // Zoom, then independently map Mumbai to screen coordinates using camera extent.
  await page.getByRole('button',{name:'Zoom in',exact:true}).click();
  await page.getByRole('button',{name:'Zoom in',exact:true}).click();
  assert.equal(await page.locator('#map-zoom-level').textContent(),'2.3×');
  const mumbai=await page.evaluate(()=>{const canvas=document.querySelector('#canvas-main'),r=canvas.getBoundingClientRect(),latSpan=Math.max(32,36/(canvas.width/canvas.height))/2.25,lonSpan=latSpan*canvas.width/canvas.height;return {x:(72.88-(83-lonSpan/2))/lonSpan*r.width,y:((22+latSpan/2)-19.08)/latSpan*r.height};});
  await page.locator('#canvas-main').click({position:mumbai});
  await idle();
  assert.deepEqual(await page.evaluate(()=>regionBounds()),{lat_min:18,lat_max:21,lon_min:71,lon_max:74});
  const beforePan=await page.evaluate(()=>({...mapCamera}));
  const panRect=await page.locator('#canvas-main').boundingBox();
  await page.mouse.move(panRect.x+panRect.width/2,panRect.y+panRect.height/2);await page.mouse.down();await page.mouse.move(panRect.x+panRect.width/2+60,panRect.y+panRect.height/2+20,{steps:5});await page.mouse.up();
  assert.notEqual(await page.evaluate(()=>mapCamera.lon),beforePan.lon);
  assert.deepEqual(await page.evaluate(()=>regionBounds()),{lat_min:18,lat_max:21,lon_min:71,lon_max:74},'Dragging must not select another region');
  await page.getByRole('button',{name:'Zoom out',exact:true}).click();
  await page.getByRole('button',{name:'Fit India to map',exact:true}).click();
  assert.equal(await page.locator('#map-zoom-level').textContent(),'1.0×');
  const requestCount=requests.length;
  await page.locator('#canvas-main').click({position:{x:5,y:panRect.height/2}});
  assert.equal(requests.length,requestCount,'Background outside the model must not select a clipped edge cell');
  await idle();
  assert.deepEqual(await page.evaluate(()=>regionBounds()),{lat_min:18,lat_max:21,lon_min:71,lon_max:74});
  assert.deepEqual(requests.at(-1).region_bounds,{lat_min:18,lat_max:21,lon_min:71,lon_max:74});
  // Independently recompute the nine selected cells' weighted accumulated rain.
  const independent=await page.evaluate(()=>{
   const b=regionBounds();let total=0,weight=0;
   for(let r=0;r<32;r++)for(let c=0;c<36;c++){const lat=6.5+r,lon=65.5+c;if(lat>=b.lat_min&&lat<=b.lat_max&&lon>=b.lon_min&&lon<=b.lon_max){const w=Math.cos(lat*Math.PI/180);weight+=w;for(const day of activeRolloutPrime)total+=day[1][r][c]*w;}}
   return total/weight;
  });
  assert.equal(await page.locator('#impact-p-cum').textContent(),independent.toFixed(3)+' mm');
  await page.route('**/api/impact/rainfall',route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'simulated busy response'})}),{times:1});
  await page.locator('#location-select').selectOption('delhi');await idle();assert(await page.evaluate(()=>lastImpact===null));assert.equal(await page.locator('#impact-p-cum').textContent(),'—');
  await page.locator('#location-select').selectOption('mumbai');await idle();assert(await page.evaluate(()=>lastImpact!==null));
  await page.getByRole('button',{name:'Run what-if',exact:true}).click();await page.waitForFunction(()=>!busy&&!!activeRolloutAlt);
  await nav('Compare worlds');
  assert.equal(await page.locator('#prime-stat').textContent(),await page.locator('#alt-stat').textContent());
  for(const channel of ['0','1','2','3','4','5']){await page.locator('#compare-channel').selectOption(channel);assert.equal(await page.locator('#channel-select').inputValue(),channel);}
  await page.locator('#compare-channel').selectOption('4');
  const maxDelta=await page.evaluate(()=>{let maximum=0;for(let r=0;r<32;r++)for(let c=0;c<36;c++)maximum=Math.max(maximum,Math.abs((activeRolloutAlt[currentDay][4][r][c]-activeRolloutPrime[currentDay][4][r][c])/100));return maximum;});
  const label=await page.locator('#diff-stat').textContent();assert(label.includes('hPa'));assert(label.includes(await page.evaluate(value=>formatMagnitude(value),maxDelta)));
  await page.locator('#compare-day').evaluate(input=>{input.value='4';input.dispatchEvent(new Event('input',{bubbles:true}));});
  assert.equal(await page.evaluate(()=>currentDay),3);
  await nav('Regional impact');assert(await page.locator('#impact-diff').textContent().then(text=>text.includes('mm')));
  await nav('Explore India');await page.locator('#location-select').selectOption('guwahati');await idle();assert.equal(await page.locator('#region-name').textContent(),'Guwahati region');
  await page.locator('#region-size').selectOption('1');await idle();assert((await page.locator('#region-footprint').textContent()).startsWith('1 model cells'));
  // Keyboard selection: north-up coordinates, explicit Enter to aggregate.
  await page.locator('#canvas-main').focus();const before=await page.evaluate(()=>selectedRegion.row);await page.keyboard.press('ArrowUp');assert.equal(await page.evaluate(()=>selectedRegion.row),before+1);await page.keyboard.press('Enter');await idle();
  // Null shock equality, then independent slot/custom preview.
  await page.locator('#preset-select').selectOption('null');await page.getByRole('button',{name:'Run what-if',exact:true}).click();await idle();
  assert(await page.evaluate(()=>JSON.stringify(activeRolloutAlt)===JSON.stringify(activeRolloutPrime)));
  await page.locator('#alternate-slot').selectOption('alt_2');await idle();
  await page.locator('#preset-select').selectOption('custom');
  await page.getByRole('button',{name:'Preview intervention',exact:true}).click();await idle();assert((await page.locator('#delta-preview').textContent()).includes('grid cells changed'));
  await page.getByRole('button',{name:'Run what-if',exact:true}).click();await idle();assert(await page.evaluate(()=>!!alternateRuns.alt_2));
  if(process.env.BROWSER_EXPLORER_SCREENSHOT)await page.locator('#view-explore').screenshot({path:process.env.BROWSER_EXPLORER_SCREENSHOT});
  const bundle=await page.evaluate(()=>api('/api/scenarios/export'));
  await page.getByRole('button',{name:'Your data & replay',exact:false}).click();
  await page.locator('#replay-file').setInputFiles({name:'replay.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(bundle))});await idle();
  assert(await page.evaluate(()=>activeRolloutAlt===null));
  await page.locator('.technical-details').filter({hasText:'Name, rerun & reset'}).locator('summary').click();
  await page.getByRole('button',{name:'Rerun saved scenario',exact:true}).click();await idle();assert(await page.evaluate(()=>!!activeRolloutAlt));
  await page.getByRole('button',{name:'Your data & replay',exact:false}).click();
  await page.locator('#input-file').setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from('{bad')});await idle();
  assert(await page.evaluate(()=>activeRolloutPrime===null&&lastImpact===null));await closeData();
  await page.locator('#horizon').fill('3');await load();assert.equal(await page.evaluate(()=>activeRolloutPrime.length),3);
  // Actual JSON upload remains available behind the data dialog.
  await page.getByRole('button',{name:'Your data & replay',exact:false}).click();await page.locator('#input-file').setInputFiles('demo_inputs/sample_initial_state.json');await idle();assert.equal(await page.evaluate(()=>activeRolloutPrime.length),3);
  if(process.env.BROWSER_ENGINE_PID){process.kill(Number(process.env.BROWSER_ENGINE_PID),'SIGTERM');await page.getByRole('button',{name:'Run what-if',exact:true}).click();await idle();assert((await page.locator('#context-info').textContent()).includes('502'));assert(await page.evaluate(()=>activeRolloutAlt===null&&lastImpact===null));}
  await nav('Model evidence');await page.waitForFunction(()=>document.querySelector('#evidence-panel table tbody tr')?.children.length===5);assert.equal(await page.locator('#evidence-panel table tbody tr').count(),6);
  if(process.env.BROWSER_SCREENSHOT)await page.screenshot({path:process.env.BROWSER_SCREENSHOT,fullPage:false});
  // Responsive layout and native setup dialog on a narrow mobile viewport.
  await page.setViewportSize({width:390,height:844});await nav('Explore India');
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  assert(await page.getByRole('button',{name:'What-if setup',exact:true}).isVisible());
  await page.getByRole('button',{name:'What-if setup',exact:true}).click();assert(await page.locator('#setup-dialog').evaluate(dialog=>dialog.open));
  await page.locator('#setup-dialog').getByRole('button',{name:'Close simulation setup',exact:true}).click();
  assert.equal(await page.locator('#setup-dialog').evaluate(dialog=>dialog.open),false);
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
  console.log(JSON.stringify({browser:'Chrome',offline_geographic_map:true,offline_satellite_relief_climate_layers:true,reference_layers_preserve_model_values:true,map_fills_viewport:true,zoom_pan_reset_and_zoomed_selection:true,outside_grid_click_rejected:true,real_map_click:true,region_bounds_match_API:true,independent_regional_rainfall:true,region_failure_clears_values:true,keyboard_region_selection:true,preset_and_custom_live_inference:true,pressure_difference_converted_once:true,synchronized_comparison_controls:true,genuine_rollout_playback:true,zero_shock_exact:true,multiple_scenarios:true,replay_import_rerun:true,json_upload:true,invalid_upload_recovery:true,mobile_no_horizontal_overflow:true,mobile_setup_navigation:true,recorded_evidence:true,genuine_upstream_failure_clears_alternate:!!process.env.BROWSER_ENGINE_PID,page_errors:errors,external_requests:external},null,2));
 }finally{try{await page.evaluate(()=>api('/api/context',undefined,'DELETE'));}catch{}await browser.close();}
})().catch(error=>{console.error(error);process.exit(1)});
