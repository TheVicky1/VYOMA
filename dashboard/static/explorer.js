/* Vyoma's offline explorer. Forecasts and impacts come from the existing API.
   Geography is an orientation overlay; it never changes or interpolates model data. */
'use strict';
const API_BASE=window.location.origin;
const $=id=>document.getElementById(id);
const CHANNELS=['t2m','tp','u10','v10','msl','tcwv'];
const unitLabels=['°C','mm/day','m/s','m/s','hPa','kg/m²'];
const layerNames=['Temperature','Rainfall','Eastward wind','Northward wind','Pressure','Column moisture'];
const LOCATIONS={central:{name:'Central India',lat:22.5,lon:79.5},mumbai:{name:'Mumbai region',lat:19.08,lon:72.88},delhi:{name:'Delhi region',lat:28.61,lon:77.21},kolkata:{name:'Kolkata region',lat:22.57,lon:88.36},chennai:{name:'Chennai region',lat:13.08,lon:80.27},bengaluru:{name:'Bengaluru region',lat:12.97,lon:77.59},guwahati:{name:'Guwahati region',lat:26.14,lon:91.74}};
const PRESETS={bay_warm_ocean:{name:'Bay warming',description:'Air temperature +3°C · moisture +15%.'},arabian_monsoon_stall:{name:'Arabian wind reduction',description:'Both wind components −40% over the Arabian Sea.'},custom:{name:'Custom change',description:'Set the area, weather variable and amount below.'},null:{name:'No change',description:'Keep the original weather unchanged.'}};
const PLAYBOOKS={
  kharif:{location:'central',size:'3',preset:'bay_warm_ocean',channel:'1',name:'Kharif Bay heatwave',desc:'Kharif sowing check: Bay warming (+3°C, +15% q) over Central India.'},
  reservoir:{location:'mumbai',size:'3',preset:'custom',channel:'1',name:'Arabian -4 hPa dam check',desc:'Reservoir dispatch: -4 hPa (-400 Pa) cyclonic anomaly over Arabian Sea.',box:[10,20,65,74,4,-400]},
  cyclone:{location:'chennai',size:'3',preset:'custom',channel:'1',name:'Bay -6 hPa deluge check',desc:'Coastal deluge: -6 hPa (-600 Pa) Bay cyclone intensification.',box:[12,20,82,90,4,-600]},
  wind:{location:'bengaluru',size:'3',preset:'arabian_monsoon_stall',channel:'2',name:'Southern wind lull',desc:'Wind corridor: -40% Arabian Sea winds over southern grid.'}
};
let activeRolloutPrime=null,activeRolloutAlt=null,currentDay=0,currentSteps=10,busy=false;
let alternateRuns={},revisions={},scenarioConfigs={},currentContext=null;
let geography=null,geoError=false,activeView='explore',mapWorld='prime',lastImpact=null;
let selectedRegion={row:16,col:14,name:'Central India',location:'central'};
let sharedScale=[0,1],playback=null;
let terrainSurface=null,climateSurface=null,satelliteSurface=null,surroundingSurface=null;
const mapCamera={zoom:1,lon:83,lat:22};
let mapDrag=null,suppressMapClick=false;
const geometryCache=new WeakMap();
const number=id=>Number($(id).value);
const selectedId=()=>$('alternate-slot').value;
const displayValue=(v,ch,delta=false)=>ch===0&&!delta?v-273.15:ch===4?v/100:v;
const formatMagnitude=v=>v!==0&&Math.abs(v)<.01?v.toExponential(2):v.toFixed(2);
const fixed=v=>Number(v).toFixed(3);
const signed=v=>(v>0?'+':'')+Number(v).toFixed(2);
const subtractMatrices=(a,b)=>a.map((row,r)=>row.map((v,c)=>v-b[r][c]));

function statusText(text,kind=''){const el=$('context-info');if(!el)return;el.textContent=text;el.className='status-message'+(kind?' '+kind:'');}
function updateControls(){
  document.querySelectorAll('button,input,select').forEach(el=>{el.disabled=busy;});
  document.querySelectorAll('[data-needs-forecast]').forEach(el=>{el.disabled=busy||!activeRolloutPrime;});
  $('day-slider').disabled=busy||!activeRolloutPrime;$('compare-day').disabled=busy||!activeRolloutPrime;
  $('run-help').textContent=!activeRolloutPrime?'Load weather in Step 1 first.':activeRolloutAlt?'Simulation complete. Inspect outputs or animate below.':'Ready — click Run simulation to compute scenario.';
  const s1=$('step-1-card'),s2=$('step-2-card'),s3=$('step-3-card');
  if(s1&&s2&&s3){
    const hasPrime=!!activeRolloutPrime,hasAlt=!!activeRolloutAlt;
    s1.classList.toggle('is-done',hasPrime);s1.classList.toggle('is-active',!hasPrime);
    s2.classList.toggle('is-done',hasAlt);s2.classList.toggle('is-active',hasPrime&&!hasAlt);
    s3.classList.toggle('is-done',hasAlt);s3.classList.toggle('is-active',hasPrime&&!hasAlt);
    $('step-1-badge').textContent='1';$('step-1-state').textContent=hasPrime?'Loaded':'Required';
    $('step-2-badge').textContent='2';$('step-2-state').textContent=hasAlt?'Complete':hasPrime?'Ready':'Waiting';
    $('step-3-badge').textContent='3';$('step-3-state').textContent=hasAlt?'Active':hasPrime?'Ready':'Locked';
  }
  const wf1=$('wf-step-1'),wf2=$('wf-step-2'),wf3=$('wf-step-3');
  if(wf1&&wf2&&wf3){
    const hasPrime=!!activeRolloutPrime,hasAlt=!!activeRolloutAlt;
    wf1.classList.toggle('is-done',hasPrime);wf1.classList.toggle('is-active',!hasPrime);
    wf2.classList.toggle('is-done',hasAlt);wf2.classList.toggle('is-active',hasPrime&&!hasAlt);
    wf3.classList.toggle('is-done',hasAlt);wf3.classList.toggle('is-active',hasPrime&&!hasAlt);
  }
  const cmpBtn=document.querySelector('[data-view="compare"]'),impBtn=document.querySelector('[data-view="impact"]');
  if(cmpBtn)cmpBtn.classList.toggle('has-data',!!activeRolloutAlt);
  if(impBtn)impBtn.classList.toggle('has-data',!!lastImpact);
  $('compare-prompt').hidden=!!activeRolloutAlt;
  $('impact-empty').hidden=!!lastImpact;
  updateZoomControls();
  document.body.classList.toggle('working',busy);
  $('main-content').setAttribute('aria-busy',String(busy));
}
async function api(path,body,method='POST'){
  const options={method,cache:'no-store'};
  if(method==='POST'){options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body??{});}
  let response;
  try{response=await fetch(API_BASE+path,options);}catch{throw Error('Cannot reach the simulator. Check the local product server and try again.');}
  if(!response.ok){
    let detail='Request could not be completed.';
    try{const data=await response.json();if(typeof data.detail==='string')detail=data.detail;}catch{}
    if(response.status===409)detail='This scenario revision changed. Select it again before retrying.';
    if(response.status===404)detail='The context or result expired. Reload weather or import your replay.';
    if(response.status===503)detail='The simulator is busy or its context limit is reached. Wait, then retry. Clear an unused workspace if needed.';
    if(response.status===502)detail='The weather engine is unavailable or its result failed validation. Restore the engine and retry.';
    throw Error(`${response.status}: ${detail.slice(0,400)}`);
  }
  return response.json();
}
async function runOperation(fn,message){
  if(busy)return;
  stopPlayback();busy=true;updateControls();if(message)statusText(message,'working');
  try{await fn();}
  catch(error){statusText(error.message,'error');try{await refreshScenarioList();}catch{}}
  finally{busy=false;updateControls();}
}
function switchView(view){
  if(!['explore','compare','impact','evidence'].includes(view))return;
  activeView=view;if(!['explore','compare'].includes(view))stopPlayback();
  document.querySelectorAll('.view-panel').forEach(panel=>panel.hidden=panel.id!==`view-${view}`);
  document.querySelectorAll('[data-view]').forEach(button=>{const selected=button.dataset.view===view;button.classList.toggle('active',selected);if(selected)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');});
  const headings={
    explore:['Monsoon Explorer','Load weather, change a condition, and discover what it means for a region.'],
    compare:['Compare Worlds','Compare baseline and scenario on the same grid and forecast day.'],
    impact:['Regional Impact','Explore how forecast rainfall changes across the area you selected.'],
    evidence:['Model Evidence','Recorded performance, source identity and limitations of the selected model.']
  };
  const pt=$('page-title'),ps=$('page-subtitle');if(pt)pt.textContent=headings[view][0];if(ps)ps.textContent=headings[view][1];
  renderActiveMaps();if(view==='impact')drawRainChart();window.scrollTo({top:0,behavior:'auto'});
}
function clearImpact(){
  lastImpact=null;
  for(const id of ['impact-p-cum','impact-a-cum','impact-diff'])$(id).textContent='—';
  $('impact-percent').textContent='Run a what-if to compare';$('impact-heavy').textContent='No current result.';
  $('impact-indicators').textContent='Low rain: below 1 mm/day. Heavy rain: above 10 mm/day.';
  $('impact-timeseries-table').replaceChildren();$('soil-proxy-output').innerHTML='<p class="micro">Load a forecast to calculate the proxy.</p>';
  $('region-prime-rain').textContent='—';$('region-change').textContent='No scenario yet';$('region-period').textContent='Load a forecast to calculate';
  clearDomainInsights();
  drawRainChart();updateControls();
}
function clearDomainInsights(){
  for(const id of ['agri-badge','dam-badge','deluge-badge','wind-badge']){const el=$(id);if(el){el.textContent='—';el.className='domain-badge';}}
  if($('domain-agri'))$('domain-agri').innerHTML='<p class="muted small">Load a forecast to assess root-zone moisture and dry-spell risk.</p>';
  if($('domain-reservoir'))$('domain-reservoir').innerHTML='<p class="muted small">Load a forecast to inspect catchment peak inflow and heavy-rain days.</p>';
  if($('domain-deluge'))$('domain-deluge').innerHTML='<p class="muted small">Load a forecast to scan grid cells crossing extreme rainfall thresholds.</p>';
  if($('domain-wind'))$('domain-wind').innerHTML='<p class="muted small">Load a forecast to track 10m wind speeds and lull windows.</p>';
}
function updateCpuTelemetry(ms,steps){
  const el=$('cpu-telemetry');if(!el)return;
  if(typeof ms==='number'&&Number.isFinite(ms)){el.textContent=`⚡ ${steps}-day rollout in ${Math.round(ms)} ms · local CPU`;el.hidden=false;}
  else{el.hidden=true;el.textContent='';}
}
function clearResults(){
  stopPlayback();activeRolloutPrime=null;activeRolloutAlt=null;alternateRuns={};revisions={};scenarioConfigs={};currentContext=null;currentDay=0;
  updateCpuTelemetry(null);document.querySelectorAll('.playbook-btn').forEach(b=>b.classList.remove('active'));
  $('input-summary').textContent='No current input.';$('source-title').textContent='No weather loaded';$('source-dates').textContent='Use the sample or upload your data';$('run-state').textContent='No scenario run yet.';
  clearImpact();renderActiveMaps();
}
function checkRun(run,scenario){
  if(!currentContext||run.state!=='succeeded'||run.context_hash!==currentContext.context_hash||run.scenario_id!==scenario||run.rollout?.length!==currentSteps)throw Error('The result does not match this forecast context. Reload weather and retry.');
}
function acceptPrime(data,label){
  clearResults();currentContext=data.context;currentSteps=data.context.steps;checkRun(data.prime_run,'prime');activeRolloutPrime=data.prime_run.rollout;
  $('day-slider').max=currentSteps;$('day-slider').value=1;$('source-title').textContent=label;
  const dates=currentContext.observed_dates??[];
  $('source-dates').textContent=dates.length?`${dates[0]} → ${dates[2]}`:'Dates not supplied · seasonal phase provided';
  $('input-summary').textContent=`Source: ${currentContext.source_provenance}\nObserved: ${dates.join(' → ')||'not supplied'}\nPhase: ${currentContext.phase.join(', ')}\nHorizon: ${currentSteps} days\nGrid: 32 × 36, one-degree cells\nChannels: t2m K, tp mm/day, u10/v10 m/s, msl Pa, tcwv kg/m²\nModel: ${currentContext.model_hash}\nContext: ${currentContext.context_hash}`;
  mapWorld='prime';updateWorldButtons();switchView('explore');
}
async function refreshScenarioList(){
  const data=await api('/api/scenarios',undefined,'GET');revisions={};scenarioConfigs={};
  for(const item of data.scenarios){revisions[item.config.scenario_id]=item.config.revision;scenarioConfigs[item.config.scenario_id]=item;}
  const item=scenarioConfigs[selectedId()];
  $('run-state').textContent=item?`${item.config.name} · revision ${item.config.revision} · ${item.latest_run?.state??'not run or evicted'}\n${item.latest_run?.timing?.inference_ms??'—'} ms · ${item.latest_run?.run_id??'no retained run'}`:'New scenario slot. Choose a condition and run it.';
}
async function loadDemo(){await runOperation(async()=>{clearResults();updateCpuTelemetry(null);const data=await api('/api/inputs/demo',{steps:number('horizon')});acceptPrime(data,'Historical weather sample');updateCpuTelemetry(data.prime_run?.timing?.inference_ms,currentSteps);await refreshScenarioList();await loadImpact();statusText(`Ready · ${currentSteps}-day original forecast loaded. Click India to inspect a region.`);},'Loading the sample and calculating your original forecast…');}
async function readJSON(file){if(!file||file.size>12*1024**2)throw Error('Select a JSON file no larger than 12 MiB.');return JSON.parse(await file.text());}
async function loadInputFile(input){
  await runOperation(async()=>{const file=input.files[0];if(!file)return;clearResults();let result;
    if(file.name.toLowerCase().endsWith('.nc')){if(file.size>8*1024**2)throw Error('NetCDF uploads are limited to 8 MiB.');const bytes=new Uint8Array(await file.arrayBuffer());let binary='';for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));result=await api('/api/inputs/netcdf',{file_b64:btoa(binary),steps:number('horizon')});}
    else{const raw=await readJSON(file);if(raw.perturbation)throw Error('Import perturbed scenarios as a saved replay. Weather upload must be unperturbed.');const payload={init_states:raw.init_states,doy_sincos:raw.doy_sincos,steps:number('horizon'),provenance:typeof raw.provenance==='object'?raw.provenance.source:(raw.provenance??file.name)};if(raw.observed_dates??raw.provenance?.dates)payload.observed_dates=raw.observed_dates??raw.provenance.dates;result=await api('/api/inputs/validate',payload);}
    acceptPrime(result,'Your weather data');updateCpuTelemetry(result.prime_run?.timing?.inference_ms,currentSteps);await refreshScenarioList();await loadImpact();$('data-dialog').close();statusText('Ready · Your original forecast is loaded. Select a region or run a what-if.');
  },'Validating your weather and calculating the original forecast…');input.value='';
}
async function loadReplayFile(input){await runOperation(async()=>{const bundle=await readJSON(input.files[0]);clearResults();const imp=await api('/api/scenarios/import',{bundle});acceptPrime(imp,'Imported replay');updateCpuTelemetry(imp.prime_run?.timing?.inference_ms,currentSteps);await refreshScenarioList();await loadImpact();$('data-dialog').close();statusText('Ready · Replay verified and original forecast recomputed. Select a saved scenario and rerun it.');},'Verifying replay compatibility and recomputing the original forecast…');input.value='';}
async function exportReplay(){if(!activeRolloutPrime)return;await runOperation(async()=>{const data=await api('/api/scenarios/export');const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const anchor=document.createElement('a');anchor.href=url;anchor.download=`vyoma-replay-${data.bundle_hash.slice(0,8)}.json`;anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000);statusText('Replay exported with input, model identity and scenario checksums.');});}
function presetChanged(){const preset=PRESETS[$('preset-select').value];$('preset-description').textContent=preset.description;$('custom-controls').open=$('preset-select').value==='custom';$('scenario-name').value=preset.name;$('delta-preview').textContent='';document.querySelectorAll('.playbook-btn').forEach(b=>b.classList.remove('active'));if(activeRolloutPrime)statusText('Condition selected. Click Run simulation to calculate the new result.');}
async function applyPlaybook(key){
  const pb=PLAYBOOKS[key];if(!pb||busy)return;
  document.querySelectorAll('.playbook-btn').forEach(b=>b.classList.toggle('active',b.dataset.playbook===key));
  $('region-size').value=pb.size;
  $('channel-select').value=pb.channel;
  $('preset-select').value=pb.preset;
  if(pb.box){
    const [s,n,w,e,ch,val]=pb.box;
    $('lat-min').value=s;$('lat-max').value=n;$('lon-min').value=w;$('lon-max').value=e;$('delta-channel').value=String(ch);$('delta-value').value=String(val);
  }
  $('custom-controls').open=false;
  $('scenario-name').value=pb.name;
  $('preset-description').textContent=pb.desc;
  const place=LOCATIONS[pb.location];
  if(place)await selectRegion(place.lat,place.lon,place.name,pb.location);
  statusText(activeRolloutPrime?`Playbook ready (${pb.name}). Click Run simulation →`:`Playbook selected (${pb.name}). Load weather in Step 1 first.`);
}
function resetIntervention(){$('preset-select').value='null';presetChanged();statusText('No-change condition selected. Click Run what-if to calculate it.');}
function intervention(){const id=selectedId();const body={scenario_id:id,name:$('scenario-name').value.trim()||PRESETS[$('preset-select').value].name,preset_type:$('preset-select').value};if(revisions[id])body.expected_revision=revisions[id];if(body.preset_type==='custom')Object.assign(body,{lat_min:number('lat-min'),lat_max:number('lat-max'),lon_min:number('lon-min'),lon_max:number('lon-max'),channel_idx:number('delta-channel'),delta_val:number('delta-value'),is_relative:false});return body;}
async function previewDelta(){if(!activeRolloutPrime)return;await runOperation(async()=>{const body=intervention();delete body.expected_revision;const result=await api('/api/interventions/preview',body);delete result.delta;$('delta-preview').textContent=`${result.changed_cells} grid cells changed. No forecast or saved scenario was modified.\n`+result.channels.filter(channel=>channel.min!==0||channel.max!==0).map(channel=>`${channel.name}: ${formatMagnitude(channel.min)} to ${formatMagnitude(channel.max)}`).join('\n')+`\nTensor checksum: ${result.delta_hash}`;statusText('Intervention preview ready. Run what-if to simulate this change.');},'Checking the physical intervention tensor…');}
async function applyIntervention(){if(!activeRolloutPrime)return;await runOperation(async()=>{const id=selectedId();activeRolloutAlt=null;delete alternateRuns[id];clearImpact();renderActiveMaps();const data=await api('/api/scenarios',intervention());checkRun(data.run,id);activeRolloutAlt=data.run.rollout;alternateRuns[id]=data.run.rollout;updateCpuTelemetry(data.run?.timing?.inference_ms,currentSteps);await refreshScenarioList();mapWorld='difference';updateWorldButtons();renderActiveMaps();await loadImpact();if($('setup-dialog').open)$('setup-dialog').close();statusText(`Forecast completed · ${data.scenario.name}. Click the map to inspect its regional impact.`);},'Running the genuine model for your what-if…');}
async function rerunSelected(){if(!activeRolloutPrime)return;await runOperation(async()=>{const id=selectedId();await refreshScenarioList();if(!revisions[id])throw Error('This scenario has not been saved. Choose a condition and Run what-if first.');activeRolloutAlt=null;delete alternateRuns[id];clearImpact();renderActiveMaps();const data=await api(`/api/scenarios/${encodeURIComponent(id)}/run`,{expected_revision:revisions[id],force:true});checkRun(data.run,id);activeRolloutAlt=data.run.rollout;alternateRuns[id]=data.run.rollout;updateCpuTelemetry(data.run?.timing?.inference_ms,currentSteps);await refreshScenarioList();mapWorld='difference';updateWorldButtons();renderActiveMaps();await loadImpact();statusText('New inference completed for the saved scenario.');},'Rerunning the saved scenario configuration…');}
async function selectAlternate(){await runOperation(async()=>{activeRolloutAlt=alternateRuns[selectedId()]??null;await refreshScenarioList();const saved=scenarioConfigs[selectedId()];updateCpuTelemetry(activeRolloutAlt?saved?.latest_run?.timing?.inference_ms:null,currentSteps);$('scenario-name').value=saved?saved.config.name:PRESETS[$('preset-select').value].name;mapWorld=activeRolloutAlt?'alternate':'prime';updateWorldButtons();clearImpact();renderActiveMaps();if(activeRolloutPrime)await loadImpact();statusText(saved?'Saved scenario selected. Rerun it if no retained result is displayed.':'New scenario slot selected. Choose a condition and Run what-if.');});}
async function resetContext(){await runOperation(async()=>{await api('/api/context',undefined,'DELETE');clearResults();$('reset-dialog').close();statusText('Workspace cleared. The map is ready for a new forecast.');});}

function regionBounds(){const half=(Number($('region-size').value)-1)/2;return {lat_min:6+Math.max(0,selectedRegion.row-half),lat_max:7+Math.min(31,selectedRegion.row+half),lon_min:65+Math.max(0,selectedRegion.col-half),lon_max:66+Math.min(35,selectedRegion.col+half)};}
function regionDescription(){const b=regionBounds();return `${b.lat_min.toFixed(1)}–${b.lat_max.toFixed(1)}°N · ${b.lon_min.toFixed(1)}–${b.lon_max.toFixed(1)}°E`;}
function updateRegionLabels(){
  const lat=6.5+selectedRegion.row,lon=65.5+selectedRegion.col,b=regionBounds();
  $('region-name').textContent=selectedRegion.name;$('impact-region-name').textContent=selectedRegion.name;$('region-coordinates').textContent=`Grid centre ${lat.toFixed(1)}°N, ${lon.toFixed(1)}°E`;
  $('region-footprint').textContent=`${(b.lat_max-b.lat_min)*(b.lon_max-b.lon_min)} model cells · ${regionDescription()}`;
  $('location-select').value=selectedRegion.location??'custom';
}
async function selectRegion(lat,lon,name,location){
  if(busy)return;
  selectedRegion={row:Math.max(0,Math.min(31,Math.floor(lat-6))),col:Math.max(0,Math.min(35,Math.floor(lon-65))),name:name??'Selected map region',location:location??'custom'};
  keepSelectedVisible();clearImpact();updateRegionLabels();renderActiveMaps();
  if(activeRolloutPrime)await runOperation(async()=>{await loadImpact();statusText(`Regional impact ready · ${selectedRegion.name} · ${regionDescription()}.`);},'Calculating rainfall for your selected model cells…');
  else statusText('Region selected. Load weather to calculate its rainfall.');
}
function chooseLocation(key){const place=LOCATIONS[key];if(place)selectRegion(place.lat,place.lon,place.name,key);}
function resizeRegion(){if(busy)return;clearImpact();updateRegionLabels();renderActiveMaps();if(activeRolloutPrime)runOperation(async()=>{await loadImpact();statusText('Regional area updated. Forecasts are unchanged; rainfall was reaggregated.');});}
function refreshPointValues(){const r=selectedRegion.row,c=selectedRegion.col;if(!activeRolloutPrime){$('region-day-weather').textContent='Load weather to see daily values.';return;}const world=activeRolloutAlt??activeRolloutPrime;const label=activeRolloutAlt?'What-if':'Original';$('region-day-weather').textContent=`Day ${currentDay+1} · ${label}: ${world[currentDay][1][r][c].toFixed(2)} mm/day rain · ${displayValue(world[currentDay][0][r][c],0).toFixed(1)}°C.`;}
async function loadImpact(){
  if(!activeRolloutPrime)return;
  const body={scenario_id:activeRolloutAlt?selectedId():'prime',compare_with_prime:!!activeRolloutAlt,region_bounds:regionBounds()};
  const data=await api('/api/impact/rainfall',body);
  if(data.context_hash!==currentContext.context_hash)throw Error('Impact result belongs to another input context. Reload weather.');
  lastImpact=data;const comparison=data.comparison;const alt=data.impact.timeseries.daily_mean_rainfall_mm_day;
  const prime=comparison?alt.map((value,i)=>value-comparison.daily_differences_mm_day[i]):alt;
  const p=comparison?comparison.prime_cumulative_mm:data.impact.cumulative_rainfall_mm;
  $('impact-p-cum').textContent=fixed(p)+' mm';$('impact-a-cum').textContent=comparison?fixed(comparison.alternate_cumulative_mm)+' mm':'—';
  $('impact-diff').textContent=comparison?signed(comparison.delta_cumulative_mm)+' mm':'—';
  $('impact-percent').textContent=comparison?(comparison.percentage_change===null?'Percentage undefined: original rainfall is zero.':signed(comparison.percentage_change)+'% versus original'):'Run a what-if to compare';
  $('region-prime-rain').replaceChildren(document.createTextNode(p.toFixed(1)));const unit=document.createElement('small');unit.textContent=' mm';$('region-prime-rain').append(unit);
  $('region-period').textContent=`${currentSteps}-day total · area average`;
  $('region-change').textContent=comparison?signed(comparison.delta_cumulative_mm)+' mm'+(comparison.percentage_change===null?'':` (${signed(comparison.percentage_change)}%)`):'Run a what-if to compare';
  $('impact-description').textContent=`${regionDescription()} · ${currentSteps} forecast days · latitude-weighted selected-cell mean. Original shown in teal; what-if in amber.`;
  renderBullets($('impact-heavy'),[[`${data.impact.benchmark_heavy_days} heavy-rain days`,`${comparison?'in the scenario':'in the baseline'} (regional daily mean > 10 mm/day)`]],'insight-bullets');
  renderBullets($('impact-indicators'),[['Longest low-rain streak:',`${data.impact.longest_low_rain_streak_days} days`],['Longest heavy-rain streak:',`${data.impact.longest_heavy_rain_streak_days} days`],['Days above 35°C (daily mean):',`${data.impact.daily_mean_temperature_above_35C_days} days`]],'insight-bullets');
  const tbody=$('impact-timeseries-table');tbody.replaceChildren();prime.forEach((v,i)=>{const row=document.createElement('tr');for(const value of [i+1,fixed(v),comparison?fixed(alt[i]):'—',comparison?signed(alt[i]-v):'—']){const cell=document.createElement('td');cell.textContent=String(value);row.append(cell);}tbody.append(row);});
  renderSoilProxy($('soil-proxy-output'),data.impact.soil_water_proxy);
  renderDomainInsights(data,prime,alt,comparison);
  drawRainChart();refreshPointValues();updateControls();
}
function computeExtremeDeluge(threshold=100){
  if(!activeRolloutPrime)return null;
  const countGrid=(world)=>{if(!world)return {cells:0,peak:0,lat:0,lon:0};let cells=0,peak=0,pLat=null,pLon=null;for(let r=0;r<32;r++)for(let c=0;c<36;c++){let sum=0;for(let d=0;d<world.length;d++)sum+=world[d][1][r][c];if(sum>threshold)cells++;if(sum>peak){peak=sum;pLat=6.5+r;pLon=65.5+c;}}return {cells,peak,lat:pLat,lon:pLon};};
  const p=countGrid(activeRolloutPrime),a=activeRolloutAlt?countGrid(activeRolloutAlt):null;
  return {threshold,prime:p,alt:a};
}
function computeWindCorridor(){
  if(!activeRolloutPrime)return null;
  const b=regionBounds();
  const dailySpeeds=(world)=>{if(!world)return null;return world.map(day=>{let sum=0,wSum=0;for(let r=0;r<32;r++)for(let c=0;c<36;c++){const lat=6.5+r,lon=65.5+c;if(lat>=b.lat_min&&lat<=b.lat_max&&lon>=b.lon_min&&lon<=b.lon_max){const w=Math.cos(lat*Math.PI/180);sum+=Math.hypot(day[2][r][c],day[3][r][c])*w;wSum+=w;}}return wSum?sum/wSum:0;});};
  const p=dailySpeeds(activeRolloutPrime),a=activeRolloutAlt?dailySpeeds(activeRolloutAlt):null;
  const stats=(arr)=>({mean:arr.reduce((x,y)=>x+y,0)/arr.length,lulls:arr.filter(v=>v<4).length,highs:arr.filter(v=>v>8).length});
  return {prime:stats(p),alt:a?stats(a):null};
}
function renderDomainInsights(data,prime,alt,comparison){
  const activeSeries=comparison?alt:prime;
  const proxy=data.impact.soil_water_proxy,cap=Number(proxy?.assumptions?.capacity_mm)||150;
  const series=proxy?.soil_moisture_series_mm||[];
  const minMoist=series.length?Math.min(...series):0,minPct=Math.round((minMoist/cap)*100);
  const falseOnset=activeSeries.some((v,i)=>v>5&&activeSeries.slice(i+1,i+6).length>=5&&activeSeries.slice(i+1,i+6).every(x=>x<1));
  const agriOk=minPct>=40&&!falseOnset;
  if($('agri-badge')){$('agri-badge').textContent=agriOk?'Proxy check met':'Dry-sequence / storage flag';$('agri-badge').className='domain-badge '+(agriOk?'ok':'warn');}
  if($('domain-agri'))$('domain-agri').innerHTML=`<ul class="insight-bullets"><li><strong>Illustrative bucket storage:</strong> ${minMoist.toFixed(1)} mm (${minPct}% of ${cap} mm cap)</li><li><strong>Low-rain streak:</strong> ${data.impact.longest_low_rain_streak_days} days (&lt;1 mm/day)</li><li><strong>Wet-to-dry sequence:</strong> ${falseOnset?'Wet onset followed by 5+ dry days':'No matching dry sequence'}</li></ul><p class="domain-note">Illustrative bucket; 4 mm/day ET. Check uses 40% storage and a wet-to-dry sequence, not validated sowing advice.</p>`;

  const peakVal=Math.max(...activeSeries),peakDay=activeSeries.indexOf(peakVal)+1;
  const heavyDays=data.impact.benchmark_heavy_days;
  if($('dam-badge')){$('dam-badge').textContent=heavyDays>=3?'3+ heavy-rain days':'Fewer than 3 heavy-rain days';$('dam-badge').className='domain-badge '+(heavyDays>=3?'warn':'ok');}
  if($('domain-reservoir'))$('domain-reservoir').innerHTML=`<ul class="insight-bullets"><li><strong>Peak daily rainfall:</strong> ${peakVal.toFixed(2)} mm/day on <strong>Day ${peakDay}</strong></li><li><strong>Heavy-rain days (&gt;10 mm):</strong> ${heavyDays} of ${activeSeries.length} days</li><li><strong>Selected-area rainfall change:</strong> ${comparison?`${signed(comparison.delta_cumulative_mm)} mm (${comparison.percentage_change===null?'—':signed(comparison.percentage_change)+'%'})`:'Run a scenario to compare'}</li></ul><p class="domain-note">Selected model-cell rainfall mean. No runoff, reservoir inflow or dam-release model.</p>`;

  const deluge=computeExtremeDeluge(100);
  if(deluge){
    const diffCells=deluge.alt?deluge.alt.cells-deluge.prime.cells:0;
    if($('deluge-badge')){$('deluge-badge').textContent=`${(deluge.alt||deluge.prime).cells} cells >100 mm total`;$('deluge-badge').className='domain-badge '+(deluge.alt&&diffCells>0?'warn':'ok');}
    const target=deluge.alt||deluge.prime;
    if($('domain-deluge'))$('domain-deluge').innerHTML=`<ul class="insight-bullets"><li><strong>Cells &gt;100 mm total:</strong> ${deluge.prime.cells} baseline${deluge.alt?` → <strong>${deluge.alt.cells} scenario</strong> (${diffCells>=0?'+':''}${diffCells})`:''}</li><li><strong>Largest accumulated rainfall:</strong> ${target.peak>0?`${target.peak.toFixed(1)} mm at ${target.lat.toFixed(1)}°N, ${target.lon.toFixed(1)}°E`:'0.0 mm; no positive-rainfall cell'}</li></ul><p class="domain-note">${currentSteps}-day totals across the full 32×36 domain, including ocean cells; not flood depth.</p>`;
  }

  const wind=computeWindCorridor();
  if(wind){
    const wDelta=wind.alt?wind.alt.mean-wind.prime.mean:null;
    const wPct=wind.alt&&wind.prime.mean>0.01?(wDelta/wind.prime.mean)*100:null;
    const wCur=wind.alt||wind.prime;
    if($('wind-badge')){$('wind-badge').textContent=wCur.lulls>=3?'3+ low-wind days':'Fewer than 3 low-wind days';$('wind-badge').className='domain-badge '+(wCur.lulls>=3?'warn':'ok');}
    if($('domain-wind'))$('domain-wind').innerHTML=`<ul class="insight-bullets"><li><strong>Mean 10m wind:</strong> ${wind.prime.mean.toFixed(2)} m/s${wind.alt?` → <strong>${wind.alt.mean.toFixed(2)} m/s</strong> (${signed(wDelta)} m/s${wPct!==null?`, ${signed(wPct)}%`:''})`:''}</li><li><strong>Low-wind lull days (&lt;4 m/s):</strong> ${wCur.lulls} days · <strong>High (&gt;8 m/s):</strong> ${wCur.highs} days</li></ul><p class="domain-note">10m surface wind magnitude; not hub-height turbine output.</p>`;
  }
}
function renderSoilProxy(container,proxy){
  container.replaceChildren();
  if(!proxy||!Array.isArray(proxy.soil_moisture_series_mm)){
    const p=document.createElement('p');p.className='micro';p.textContent='Load a forecast to calculate the proxy.';container.append(p);return;
  }
  const a=proxy.assumptions||{},cap=Number(a.capacity_mm)||150,init=Number(a.initial_moisture_mm)||0,et=Number(a.daily_et_mm)||0,fin=Number(proxy.final_moisture_mm)||0;
  const pct=Math.max(0,Math.min(100,Math.round((fin/cap)*100)));
  const stats=document.createElement('div');stats.className='soil-stats';
  for(const [label,val] of [['Initial',`${init} mm`],['Final Storage',`${fixed(fin)} mm (${pct}%)`],['Capacity',`${cap} mm`],['Daily ET',`${et} mm/day`]]){
    const box=document.createElement('div');box.className='soil-stat';
    const sp=document.createElement('span');sp.textContent=label;
    const st=document.createElement('strong');st.textContent=val;
    box.append(sp,st);stats.append(box);
  }
  const wrap=document.createElement('div');wrap.className='table-scroll soil-table-wrap';
  const tbl=document.createElement('table');
  const thead=document.createElement('thead');const hr=document.createElement('tr');
  for(const h of ['Day','Soil Moisture','Capacity','Drainage']){const th=document.createElement('th');th.textContent=h;hr.append(th);}
  thead.append(hr);
  const tbody=document.createElement('tbody');
  const series=proxy.soil_moisture_series_mm,drain=proxy.drainage_series_mm||[];
  series.forEach((val,idx)=>{
    const tr=document.createElement('tr');
    const cPct=Math.max(0,Math.min(100,Math.round((Number(val)/cap)*100)));
    const cells=[idx===0?'Day 0 (Init)':`Day ${idx}`,`${fixed(val)} mm`,`${cPct}%`,idx===0?'—':`${fixed(drain[idx-1]||0)} mm`];
    for(const txt of cells){const td=document.createElement('td');td.textContent=txt;tr.append(td);}
    tbody.append(tr);
  });
  tbl.append(thead,tbody);wrap.append(tbl);
  const note=document.createElement('p');note.className='micro soil-note';
  note.textContent=`${proxy.model||'Water bucket proxy'} — ${a.agronomic_disclaimer||'Simplified proxy model; not agronomic ground truth.'}`;
  container.append(stats,wrap,note);
}
function drawRainChart(){
  const canvas=$('rain-chart'),ctx=canvas.getContext('2d');const width=Math.max(280,Math.round(canvas.getBoundingClientRect().width||1000)),height=240,dpr=Math.min(2,window.devicePixelRatio||1);canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,width,height);
  if(!lastImpact){ctx.font='13px sans-serif';ctx.fillStyle='#3b5d72';ctx.fillText('Load weather to see the daily rainfall curve.',42,80);return;}
  const c=lastImpact.comparison,alt=lastImpact.impact.timeseries.daily_mean_rainfall_mm_day,prime=c?alt.map((v,i)=>v-c.daily_differences_mm_day[i]):alt;
  const max=Math.max(1,...prime,...(c?alt:[]))*1.12,left=42,right=width-12,top=18,bottom=height-32;
  ctx.font='11px sans-serif';ctx.textAlign='right';
  for(let i=0;i<=4;i++){const y=bottom-(bottom-top)*i/4;ctx.strokeStyle='rgba(148,180,210,0.12)';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillStyle='#3b5d72';ctx.fillText((max*i/4).toFixed(1),left-8,y+4);}
  const x=i=>left+(right-left)*(prime.length===1?.5:i/(prime.length-1));
  [prime,c?alt:null].forEach((values,index)=>{
    if(!values)return;
    const color=index?'#936125':'#236a91';
    const fillGrad=ctx.createLinearGradient(0,top,0,bottom);
    fillGrad.addColorStop(0,index?'rgba(245,158,11,0.2)':'rgba(56,189,248,0.2)');
    fillGrad.addColorStop(1,'transparent');
    ctx.beginPath();
    values.forEach((v,i)=>{const y=bottom-v/max*(bottom-top);i?ctx.lineTo(x(i),y):ctx.moveTo(x(i),y);});
    ctx.lineTo(x(values.length-1),bottom);ctx.lineTo(x(0),bottom);ctx.closePath();
    ctx.fillStyle=fillGrad;ctx.fill();
    ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=2.6;ctx.beginPath();
    values.forEach((v,i)=>{const y=bottom-v/max*(bottom-top);i?ctx.lineTo(x(i),y):ctx.moveTo(x(i),y);});
    ctx.stroke();
    values.forEach((v,i)=>{const y=bottom-v/max*(bottom-top);ctx.beginPath();ctx.arc(x(i),y,3.5,0,Math.PI*2);ctx.fill();ctx.strokeStyle='#05070B';ctx.lineWidth=1.5;ctx.stroke();});
  });
  ctx.textAlign='center';ctx.fillStyle='#3b5d72';const stride=Math.max(1,Math.ceil(prime.length/Math.max(2,Math.floor(width/65))));prime.forEach((v,i)=>{if(i%stride===0||i===prime.length-1)ctx.fillText('Day '+(i+1),x(i),height-10);});
}

function mapViewport(canvas){
  if(canvas.id!=='canvas-main')return {west:65,east:101,south:6,north:38};
  const aspect=canvas.width/canvas.height,latSpan=Math.max(32,36/aspect)/mapCamera.zoom,lonSpan=latSpan*aspect;
  return {west:mapCamera.lon-lonSpan/2,east:mapCamera.lon+lonSpan/2,south:mapCamera.lat-latSpan/2,north:mapCamera.lat+latSpan/2};
}
function projection(canvas){const b=mapViewport(canvas);return {x:lon=>(lon-b.west)/(b.east-b.west)*canvas.width,y:lat=>(b.north-lat)/(b.north-b.south)*canvas.height};}
function drawSurface(ctx,image,project,bounds){ctx.drawImage(image,project.x(bounds[0]),project.y(bounds[3]),project.x(bounds[2])-project.x(bounds[0]),project.y(bounds[1])-project.y(bounds[3]));}
function updateZoomControls(){
  $('map-zoom-in').disabled=busy||mapCamera.zoom>=8;$('map-zoom-out').disabled=busy||mapCamera.zoom<=1;
  $('map-zoom-level').textContent=mapCamera.zoom.toFixed(1)+'×';
  $('canvas-main').style.touchAction=mapCamera.zoom>1?'none':'pan-y';
  $('canvas-main').classList.toggle('zoomed',mapCamera.zoom>1);
}
function keepSelectedVisible(){
  if(mapCamera.zoom<=1)return;const b=mapViewport($('canvas-main')),lon=65.5+selectedRegion.col,lat=6.5+selectedRegion.row;
  if(lon<b.west||lon>b.east||lat<b.south||lat>b.north){mapCamera.lon=lon;mapCamera.lat=lat;constrainCamera();}
}
function constrainCamera(){
  const b=mapViewport($('canvas-main')),dx=(b.east-b.west)/2,dy=(b.north-b.south)/2;
  mapCamera.lon=dx<38?Math.max(45+dx,Math.min(121-dx,mapCamera.lon)):83;
  mapCamera.lat=dy<22.5?Math.max(dy,Math.min(45-dy,mapCamera.lat)):22.5;
}
function zoomMap(factor){if(busy||!Number.isFinite(factor)||factor<=0)return;mapCamera.zoom=Math.max(1,Math.min(8,mapCamera.zoom*factor));if(mapCamera.zoom===1){mapCamera.lon=83;mapCamera.lat=22;}else constrainCamera();$('map-tooltip').hidden=true;renderActiveMaps();}
function fitIndia(){mapCamera.zoom=1;mapCamera.lon=83;mapCamera.lat=22;$('map-tooltip').hidden=true;renderActiveMaps();}

function colorAt(t,delta,ch){
  const palettes=delta?['#38bdf8','#091322','#f59e0b']:ch===0?['#1e3a8a','#0d9488','#d97706','#dc2626']:ch===4?['#0d2238','#3b82f6','#93c5fd']:['#0a2540','#175a7a','#22a0a0','#48ca90','#f6e05e'];
  t=Math.max(0,Math.min(1,t));const n=t*(palettes.length-1),i=Math.min(palettes.length-2,Math.floor(n)),f=n-i;
  const rgb=s=>[1,3,5].map(k=>parseInt(s.slice(k,k+2),16)),a=rgb(palettes[i]),b=rgb(palettes[i+1]);return `rgb(${a.map((v,k)=>Math.round(v+(b[k]-v)*f)).join(',')})`;
}
function absoluteScale(ch){let min=Infinity,max=-Infinity;for(const world of [activeRolloutPrime,activeRolloutAlt])if(world)for(const row of world[currentDay][ch])for(const value of row){const v=displayValue(value,ch);min=Math.min(min,v);max=Math.max(max,v);}return Number.isFinite(min)?[min,max]:[0,1];}
function deltaScale(ch){if(!activeRolloutPrime||!activeRolloutAlt)return 0;let max=0;for(let r=0;r<32;r++)for(let c=0;c<36;c++)max=Math.max(max,Math.abs(displayValue(activeRolloutAlt[currentDay][ch][r][c]-activeRolloutPrime[currentDay][ch][r][c],ch,true)));return max;}
function referencePaths(canvas){
  const cached=geometryCache.get(canvas);
  if(cached?.width===canvas.width&&cached?.height===canvas.height&&cached?.geography===geography&&cached?.camera===JSON.stringify(mapViewport(canvas)))return cached.paths;
  const project=projection(canvas),paths=(geography?.features??[]).map(feature=>{
    const path=new Path2D(),geometry=feature.geometry,polygons=geometry.type==='Polygon'?[geometry.coordinates]:geometry.type==='MultiPolygon'?geometry.coordinates:[];
    for(const polygon of polygons)for(const ring of polygon){ring.forEach(([lon,lat],i)=>i?path.lineTo(project.x(lon),project.y(lat)):path.moveTo(project.x(lon),project.y(lat)));path.closePath();}
    return {path,india:feature.properties.code==='IND'};
  });
  geometryCache.set(canvas,{width:canvas.width,height:canvas.height,geography,paths,camera:JSON.stringify(mapViewport(canvas))});return paths;
}
function sizeMap(canvas){
  if(canvas.id==='canvas-main'){
    const parent=canvas.parentElement.getBoundingClientRect();if(parent.width<1||parent.height<1)return;
    canvas.style.width=parent.width+'px';canvas.style.height=parent.height+'px';
  }
  const rect=canvas.getBoundingClientRect();if(rect.width<1)return;
  const width=Math.max(720,Math.min(2880,Math.round(rect.width*Math.min(2,window.devicePixelRatio||1))));
  const height=Math.round(canvas.id==='canvas-main'?width*rect.height/rect.width:width*32/36);
  if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height;}
}
function paintMap(canvas,world,options={}){
  sizeMap(canvas);
  const ctx=canvas.getContext('2d'),project=projection(canvas),ch=Number($('channel-select').value),scale=sharedScale,delta=options.delta,paths=referencePaths(canvas);
  ctx.clearRect(0,0,canvas.width,canvas.height);
  ctx.fillStyle='#08101C';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.save();ctx.beginPath();ctx.rect(0,0,canvas.width,canvas.height);ctx.clip();
  ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
  if(surroundingSurface)drawSurface(ctx,surroundingSurface,project,[45,0,121,45]);
  if(satelliteSurface&&$('surface-select').value!=='terrain'){drawSurface(ctx,satelliteSurface,project,[65,6,101,38]);}
  else if(terrainSurface){
    const land=new Path2D();for(const {path} of paths)land.addPath(path);
    ctx.save();if(paths.length)ctx.clip(land,'evenodd');ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';drawSurface(ctx,terrainSurface,project,[65,6,101,38]);ctx.restore();
  }
  else for(const {path,india} of paths){ctx.fillStyle=india?'#162335':'#111A28';ctx.fill(path,'evenodd');}
  if($('surface-select').value==='climate'&&climateSurface){ctx.globalAlpha=.78;ctx.imageSmoothingEnabled=false;drawSurface(ctx,climateSurface,project,[65,6,101,38]);ctx.globalAlpha=1;}

  if(world){const maxDelta=deltaScale(ch);ctx.globalAlpha=Number($('weather-opacity').value)/100;for(let r=0;r<32;r++)for(let c=0;c<36;c++){const value=delta?displayValue(activeRolloutAlt[currentDay][ch][r][c]-activeRolloutPrime[currentDay][ch][r][c],ch,true):displayValue(world[currentDay][ch][r][c],ch);const t=delta?(maxDelta===0?.5:.5+value/(2*maxDelta)):(value-scale[0])/Math.max(1e-10,scale[1]-scale[0]);ctx.fillStyle=colorAt(t,delta,ch);ctx.fillRect(project.x(65+c),project.y(7+r),project.x(66+c)-project.x(65+c)+.25,project.y(6+r)-project.y(7+r)+.25);}ctx.globalAlpha=1;}
  ctx.strokeStyle='rgba(121,189,232,0.08)';ctx.lineWidth=.7;for(let lon=65;lon<=101;lon+=5){ctx.beginPath();ctx.moveTo(project.x(lon),0);ctx.lineTo(project.x(lon),canvas.height);ctx.stroke();}for(let lat=10;lat<=35;lat+=5){ctx.beginPath();ctx.moveTo(0,project.y(lat));ctx.lineTo(canvas.width,project.y(lat));ctx.stroke();}
  for(const {path,india} of paths){ctx.strokeStyle=india?'rgba(236,246,255,.85)':'rgba(222,235,245,.35)';ctx.lineWidth=india?1.2:.65;ctx.stroke(path);}
  const textScale=canvas.width/(canvas.getBoundingClientRect().width||600)*(canvas.id==='canvas-main'?1:.72);
  const label=(text,lon,lat,size,color='#C2D6EC')=>{ctx.font=`600 ${size*textScale}px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`;ctx.textAlign='center';ctx.textBaseline='middle';ctx.lineWidth=3.5;ctx.strokeStyle='rgba(5,7,11,0.88)';ctx.strokeText(text,project.x(lon),project.y(lat));ctx.fillStyle=color;ctx.fillText(text,project.x(lon),project.y(lat));};
  label('I N D I A',79,23,18,'#E2EDF8');label('PAKISTAN',69,29,10.5,'#8EA2B8');label('NEPAL',84,29,9.5,'#8EA2B8');label('BANGLADESH',91.7,24,9,'#8EA2B8');label('SRI LANKA',82,7.5,9.5,'#8EA2B8');label('ARABIAN SEA',68.5,15.5,11.5,'#4E7294');label('BAY OF BENGAL',88.5,15,11.5,'#4E7294');
  if(canvas.id==='canvas-main')for(const [key,p] of Object.entries(LOCATIONS)){if(key==='central')continue;ctx.beginPath();ctx.arc(project.x(p.lon),project.y(p.lat),3,0,Math.PI*2);ctx.fillStyle='#79BDE8';ctx.fill();ctx.strokeStyle='#05070B';ctx.lineWidth=1;ctx.stroke();const offsets={mumbai:[-1.8,-.6],bengaluru:[-1.8,-.65],chennai:[1.8,-.65],guwahati:[1.8,-.5]};const [dx,dy]=offsets[key]??[.15,-.8];label(p.name.replace(' region',''),p.lon+dx,p.lat+dy,9,'#A8C5E0');}
  if(world&&!delta&&$('wind-overlay').checked){ctx.strokeStyle='#79BDE8';ctx.lineWidth=1.3;for(let r=2;r<32;r+=4)for(let c=2;c<36;c+=4){let u=world[currentDay][2][r][c],v=world[currentDay][3][r][c],length=Math.hypot(u,v);if(length<.01)continue;u=u/length*7;v=v/length*7;const x=project.x(65.5+c),y=project.y(6.5+r);ctx.beginPath();ctx.moveTo(x-u,y+v);ctx.lineTo(x+u,y-v);ctx.lineTo(x+u*.4-v*.35,y-v*.4-u*.35);ctx.stroke();}}
  const saved=scenarioConfigs[selectedId()]?.config?.region_geometry;
  if(activeRolloutAlt&&saved?.lat_range&&saved?.lon_range){const [south,north]=saved.lat_range,[west,east]=saved.lon_range;ctx.strokeStyle='#F59E0B';ctx.lineWidth=2;ctx.setLineDash([5,4]);ctx.strokeRect(project.x(west),project.y(north),project.x(east)-project.x(west),project.y(south)-project.y(north));ctx.setLineDash([]);}
  const box=regionBounds();ctx.fillStyle='rgba(121,189,232,0.14)';ctx.fillRect(project.x(box.lon_min),project.y(box.lat_max),project.x(box.lon_max)-project.x(box.lon_min),project.y(box.lat_min)-project.y(box.lat_max));ctx.strokeStyle='#79BDE8';ctx.lineWidth=2;ctx.strokeRect(project.x(box.lon_min),project.y(box.lat_max),project.x(box.lon_max)-project.x(box.lon_min),project.y(box.lat_min)-project.y(box.lat_max));
  const cx=project.x(65.5+selectedRegion.col),cy=project.y(6.5+selectedRegion.row);ctx.beginPath();ctx.arc(cx,cy,4.5,0,Math.PI*2);ctx.fillStyle='#FFF';ctx.fill();ctx.lineWidth=2;ctx.strokeStyle='#3C91C9';ctx.stroke();
  ctx.restore();
}
function updateWorldButtons(){document.querySelectorAll('[data-world]').forEach(button=>{const active=button.dataset.world===mapWorld;button.classList.toggle('active',active);button.setAttribute('aria-pressed',String(active));});}
function renderActiveMaps(){
  updateZoomControls();
  const surface=$('surface-select').value,climate=surface==='climate';
  $('weather-opacity-value').value=$('weather-opacity').value+'%';
  $('climate-key').hidden=!climate;
  $('surface-note').textContent=climate?(climateSurface?'Climate zones · 1991–2020 averages (Beck et al.). Not forecast changes.':'Climate reference unavailable. Surface remains visible.'):surface==='satellite'?(satelliteSurface?'NASA Blue Marble · static composite, not live imagery. Forecast grid: 1°.':'Satellite reference unavailable or loading. Terrain / outlines remain usable.'):(terrainSurface?'Natural Earth terrain · static reference. Forecast grid: 1°.':'Terrain reference unavailable or loading. Outlines remain usable.');
  $('surface-attribution').textContent=climate?'NASA · Natural Earth · Beck et al. (2023), CC BY 4.0':surface==='satellite'&&satelliteSurface?'NASA Earth Observatory · Blue Marble':'Natural Earth · shaded relief';
  const ch=Number($('channel-select').value);sharedScale=absoluteScale(ch);
  const selected=mapWorld==='prime'?activeRolloutPrime:activeRolloutAlt;
  paintMap($('canvas-main'),selected,{delta:mapWorld==='difference'&&!!activeRolloutAlt});
  paintMap($('canvas-prime'),activeRolloutPrime);paintMap($('canvas-alt'),activeRolloutAlt);paintMap($('canvas-diff'),activeRolloutAlt,{delta:!!activeRolloutAlt});
  $('map-empty').hidden=!!selected;
  if(!selected){$('map-empty').querySelector('strong').textContent=mapWorld==='prime'?'India is ready to explore.':'Your second world starts with a what-if.';$('map-empty').querySelector('span:last-child').textContent=geoError?'Geographic outlines could not load. Reload the page to retry.':mapWorld==='prime'?'Load a sample forecast above to bring the weather into view.':'Load weather, then use Run what-if in the setup panel.';}
  const difference=mapWorld==='difference',max=deltaScale(ch),low=difference?-max:sharedScale[0],high=difference?max:sharedScale[1];
  $('legend-low').textContent=selected?formatMagnitude(low):'—';$('legend-high').textContent=selected?formatMagnitude(high):'—';$('legend-title').textContent=selected?`${difference?'What-if − original':layerNames[ch]} · ${unitLabels[ch]} · Day ${currentDay+1}`:'Load weather to show the scale';
  $('map-legend').querySelector('.legend-gradient').style.background=`linear-gradient(90deg,${[0,.25,.5,.75,1].map(t=>colorAt(t,difference,ch)).join(',')})`;
  const common=`Common scale: ${formatMagnitude(sharedScale[0])} to ${formatMagnitude(sharedScale[1])} ${unitLabels[ch]}`;
  $('prime-stat').textContent=activeRolloutPrime?common:'Load a forecast to begin.';$('alt-stat').textContent=activeRolloutAlt?common:'Run a what-if to compare.';$('diff-stat').textContent=activeRolloutAlt?`Max |Δ|: ${formatMagnitude(max)} ${unitLabels[ch]}`:'No difference available.';
  const regionMean=(world)=>{if(!world)return null;const b=regionBounds();let sum=0,wSum=0;for(let r=0;r<32;r++)for(let c=0;c<36;c++){const lat=6.5+r,lon=65.5+c;if(lat>=b.lat_min&&lat<=b.lat_max&&lon>=b.lon_min&&lon<=b.lon_max){const w=Math.cos(lat*Math.PI/180);sum+=displayValue(world[currentDay][ch][r][c],ch)*w;wSum+=w;}}return wSum?sum/wSum:null;};
  const pMean=regionMean(activeRolloutPrime),aMean=regionMean(activeRolloutAlt);
  if($('cmp-val-prime'))$('cmp-val-prime').textContent=pMean!==null?`${selectedRegion.name}: ${formatMagnitude(pMean)} ${unitLabels[ch]}`:'—';
  if($('cmp-val-alt'))$('cmp-val-alt').textContent=aMean!==null?`${selectedRegion.name}: ${formatMagnitude(aMean)} ${unitLabels[ch]}`:'Run What-If';
  if($('cmp-val-diff'))$('cmp-val-diff').textContent=(pMean!==null&&aMean!==null)?`Δ ${signed(aMean-pMean)} ${unitLabels[ch]}`:'—';
  const cs=$('compare-scale'),deluge=computeExtremeDeluge(100);
  if(activeRolloutPrime){
    const items=[['Layer & Day:',`${layerNames[ch]} · Day ${currentDay+1}`],['Common Scale:',`${formatMagnitude(sharedScale[0])} to ${formatMagnitude(sharedScale[1])} ${unitLabels[ch]}`],['Difference Scale:',`±${formatMagnitude(max)} ${unitLabels[ch]} (zero-centered)`]];
    if(deluge)items.push(['Extreme (>100 mm):',`${deluge.prime.cells} baseline${deluge.alt?` → ${deluge.alt.cells} scenario`:''} cells (peak ${deluge.alt?deluge.alt.peak.toFixed(1):deluge.prime.peak.toFixed(1)} mm)`]);
    items.push(['Solid Blue Box:',`Inspected region (${selectedRegion.name})`],['Dashed Amber Box:','Saved intervention area']);
    renderBullets(cs,items,'compare-pointers');
  }else{
    cs.textContent='Country outlines are geographic reference. Weather appears after you load a forecast.';
  }
  $('compare-channel').value=String(ch);$('compare-day').max=currentSteps;$('compare-day').value=currentDay+1;$('compare-day-label').textContent=String(currentDay+1);
  $('day-label').textContent=String(currentDay+1);if($('day-total'))$('day-total').textContent=` / ${currentSteps}`;
  const pct=currentSteps>1?(currentDay/(currentSteps-1))*100:100;
  $('day-slider').style.setProperty('--yt-progress',pct+'%');
  $('compare-day').style.setProperty('--yt-progress',pct+'%');
  $('forecast-date').textContent=forecastDate();refreshPointValues();updateRegionLabels();
}
function forecastDate(){const last=currentContext?.observed_dates?.[2];if(!last)return activeRolloutPrime?`${currentSteps}-day model rollout`:'Load weather to begin';const date=new Date(last+'T00:00:00Z');date.setUTCDate(date.getUTCDate()+currentDay+1);return date.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});}
function onDaySliderChange(value){if(!activeRolloutPrime)return;currentDay=Math.max(0,Math.min(currentSteps-1,Number(value)-1));$('day-slider').value=currentDay+1;renderActiveMaps();}
function stopPlayback(){if(playback!==null)clearInterval(playback);playback=null;document.querySelectorAll('[data-play-forecast]').forEach(button=>{button.textContent='▶ Play';button.setAttribute('aria-label','Play forecast');button.setAttribute('aria-pressed','false');});const sb=$('sidebar-play-btn');if(sb){sb.textContent='▶ Animate forecast';sb.setAttribute('aria-pressed','false');}}
function togglePlayback(){if(!activeRolloutPrime||busy)return;if(playback!==null){stopPlayback();return;}if(currentDay>=currentSteps-1)onDaySliderChange(1);document.querySelectorAll('[data-play-forecast]').forEach(button=>{button.textContent='Ⅱ Pause';button.setAttribute('aria-label','Pause forecast');button.setAttribute('aria-pressed','true');});const sb=$('sidebar-play-btn');if(sb){sb.textContent='Ⅱ Pause animation';sb.setAttribute('aria-pressed','true');}playback=setInterval(()=>{if(currentDay>=currentSteps-1){stopPlayback();return;}onDaySliderChange(currentDay+2);},900);}
function stepDay(delta){if(activeRolloutPrime)onDaySliderChange(currentDay+1+delta);}
function canvasPoint(event){const canvas=$('canvas-main'),rect=canvas.getBoundingClientRect(),b=mapViewport(canvas);return {lon:b.west+(event.clientX-rect.left)/rect.width*(b.east-b.west),lat:b.north-(event.clientY-rect.top)/rect.height*(b.north-b.south)};}
const insideForecast=point=>point.lon>=65&&point.lon<101&&point.lat>=6&&point.lat<38;
function mapHover(event){if(mapDrag?.moved)return;const point=canvasPoint(event);if(!insideForecast(point)){$('map-tooltip').hidden=true;return;}const row=Math.max(0,Math.min(31,Math.floor(point.lat-6))),col=Math.max(0,Math.min(35,Math.floor(point.lon-65)));const tip=$('map-tooltip'),canvas=$('canvas-main'),rect=canvas.getBoundingClientRect(),parent=canvas.parentElement.getBoundingClientRect();const ch=Number($('channel-select').value);const world=mapWorld==='prime'?activeRolloutPrime:activeRolloutAlt;let text=`${(6.5+row).toFixed(1)}°N, ${(65.5+col).toFixed(1)}°E`;
  if(world){const value=mapWorld==='difference'?displayValue(activeRolloutAlt[currentDay][ch][row][col]-activeRolloutPrime[currentDay][ch][row][col],ch,true):displayValue(world[currentDay][ch][row][col],ch);text+=`\n${mapWorld==='difference'?'Change':layerNames[ch]}: ${formatMagnitude(value)} ${unitLabels[ch]}`;}
  text+='\nClick to inspect this region';tip.textContent=text;tip.hidden=false;tip.style.left=Math.max(5,Math.min(parent.width-210,event.clientX-parent.left+14))+'px';tip.style.top=Math.max(5,Math.min(parent.height-76,event.clientY-parent.top+14))+'px';}

async function engineStatus(){const lbl=$('engine-label'),dot=$('engine-indicator');if(!lbl||!dot)return;try{const response=await fetch(API_BASE+'/api/health',{cache:'no-store'});const data=await response.json();lbl.textContent=data.status==='ready'?'Engine ready':data.status==='busy'?'Engine working':'Engine unavailable';dot.className='status-dot '+(data.status==='ready'?'ready':data.status==='busy'?'':'error');}catch{lbl.textContent='Engine unreachable';dot.className='status-dot error';}}
const appendText=(parent,tag,text,className)=>{const element=document.createElement(tag);element.textContent=text;if(className)element.className=className;parent.append(element);return element;};
function renderBullets(target,items,className){const list=document.createElement('ul');list.className=className;for(const [label,value] of items){const li=document.createElement('li');appendText(li,'strong',label);li.append(document.createTextNode(' '+value));list.append(li);}target.replaceChildren(list);}
function compact(value,depth=0){if(depth>7)return 'Further detail available in report API';if(Array.isArray(value))return value.length>20?{record_count:value.length,note:'Detailed records available in report API'}:value.map(item=>compact(item,depth+1));if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).filter(([key])=>!key.includes('per_window')).map(([key,item])=>[key,compact(item,depth+1)]));return value;}
async function loadMetadata(){
  try{const response=await fetch(API_BASE+'/api/metadata',{cache:'no-store'});if(!response.ok)throw Error('Model metadata unavailable.');const metadata=await response.json();$('model-badge').textContent=`Model: ${metadata.model.model_name}\n${metadata.model.model_hash}`;}
  catch(error){$('model-badge').textContent=error.message;}
  await engineStatus();
  const panel=$('evidence-panel');panel.replaceChildren();
  const makeCard=(title)=>{const card=document.createElement('section');card.className='card evidence-section-card';if(title)appendText(card,'h3',title);panel.append(card);return card;};
  try{
    const response=await fetch(API_BASE+'/api/science-report',{cache:'no-store'});if(!response.ok)throw Error('No compatible validation report is available.');
    const result=await response.json(),report=result.report;
    const summaryCard=makeCard('Recorded Validation · Selected Checkpoint');
    appendText(summaryCard,'p',`${result.kind} · ${result.source}\nCheckpoint: ${report.checkpoint_hash}`,'evidence-identity');
    for(const warning of result.source_note_warnings??[])appendText(summaryCard,'p',warning,'evidence-warning');
    appendText(summaryCard,'p','Errors are measured against held-out validation targets. Positive skill beats the better recorded baseline; negative values are shown as recorded. A live scenario has no measured accuracy without future truth.','evidence-lead');

    const tableCard=makeCard('Per-Lead Forecast Accuracy & Skill');
    const wrapper=document.createElement('div');wrapper.className='table-scroll';const table=document.createElement('table'),caption=document.createElement('caption');caption.className='sr-only';caption.textContent='Latitude-weighted RMSE by channel and lead; day-four skill';table.append(caption);const header=document.createElement('tr');for(const text of ['Variable','RMSE Day 1','RMSE Day 4','RMSE Day 8','Skill Day 4'])appendText(header,'th',text);const thead=document.createElement('thead');thead.append(header);table.append(thead);const body=document.createElement('tbody');
    CHANNELS.forEach((channel,i)=>{const row=document.createElement('tr'),units=['K','mm/day','m/s','m/s','Pa','kg/m²'];const format=value=>typeof value==='number'?value.toPrecision(4):'Not recorded';for(const text of [`${channel} (${units[i]})`,...['day_1','day_4','day_8'].map(lead=>format(report.per_lead_metrics?.[lead]?.lat_weighted_rmse?.[channel])),format(report.per_lead_metrics?.day_4?.skill_vs_best?.[channel])])appendText(row,'td',text);body.append(row);});table.append(body);wrapper.append(table);tableCard.append(wrapper);

    const limCard=makeCard('Limitations & Provenance');
    const ul=document.createElement('ul');ul.className='evidence-list';
    for(const limitation of report.limitations??[]){const li=document.createElement('li');li.textContent=limitation;ul.append(li);}
    limCard.append(ul);

    const diagCard=makeCard('Diagnostics & Benchmarks');
    const details=document.createElement('details');appendText(details,'summary','Training context, rain scores & structure diagnostics');appendText(details,'pre',JSON.stringify(compact({training:result.training_evidence,split:report.dataset_split_hashes,rain:report.rain_contingency,leads:report.per_lead_metrics,ablations:report.ablations}),null,2));diagCard.append(details);
    const shocks=await fetch(API_BASE+'/api/science-report?kind=shocks',{cache:'no-store'});const shockDetails=document.createElement('details');appendText(shockDetails,'summary','Recorded shock diagnostics · same checkpoint');if(shocks.ok){const data=await shocks.json();appendText(shockDetails,'pre',JSON.stringify(compact({source:data.source,diagnostics:data.report.shock_diagnostics,limitations:data.report.limitations}),null,2));}else appendText(shockDetails,'p','No compatible recorded shock report is available. This is not a passed shock benchmark.');diagCard.append(shockDetails);
  }catch(error){appendText(panel,'p',error.message,'muted');}
}
async function loadSurfaces(){
  const load=async url=>{const image=new Image();image.src=url;await image.decode();return image;};
  await Promise.allSettled([
    load('/static/data/india-surroundings.webp').then(image=>{surroundingSurface=image;renderActiveMaps();}).catch(()=>renderActiveMaps()),
    load('/static/data/india-satellite.webp').then(image=>{satelliteSurface=image;renderActiveMaps();}).catch(()=>renderActiveMaps()),
    load('/static/data/india-relief.webp').then(image=>{terrainSurface=image;renderActiveMaps();}).catch(()=>renderActiveMaps()),
    load('/static/data/india-climate-classes.png').then(image=>{
      const canvas=document.createElement('canvas');canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;
      const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(image,0,0);const pixels=ctx.getImageData(0,0,canvas.width,canvas.height),colors=[[55,185,153],[224,184,106],[155,206,117],[156,175,240],[231,239,245]];
      for(let i=0;i<pixels.data.length;i+=4){const code=pixels.data[i];if(code<1||code>30){pixels.data[i+3]=0;continue;}const color=colors[code<=3?0:code<=7?1:code<=16?2:code<=28?3:4];pixels.data[i]=color[0];pixels.data[i+1]=color[1];pixels.data[i+2]=color[2];pixels.data[i+3]=255;}
      ctx.putImageData(pixels,0,0);climateSurface=canvas;renderActiveMaps();
    }).catch(()=>{if($('surface-select').value==='climate')renderActiveMaps();})
  ]);
}
async function loadGeography(){try{const response=await fetch('/static/data/region-outline.geojson');if(!response.ok)throw Error('No geographic outline');geography=await response.json();}catch{geoError=true;}renderActiveMaps();}
function openSetup(){$('setup-dialog-body').append($('setup-sidebar'));$('setup-dialog').showModal();}
window.addEventListener('DOMContentLoaded',()=>{
  $('setup-dialog').addEventListener('close',()=>$('main-content').prepend($('setup-sidebar')));
  window.matchMedia('(min-width:761px)').addEventListener('change',event=>{if(event.matches&&$('setup-dialog').open)$('setup-dialog').close();});
  document.querySelectorAll('[data-view]').forEach(button=>button.addEventListener('click',()=>switchView(button.dataset.view)));
  document.querySelectorAll('[data-world]').forEach(button=>button.addEventListener('click',()=>{mapWorld=button.dataset.world;updateWorldButtons();renderActiveMaps();}));
  document.querySelectorAll('[data-dialog]').forEach(button=>button.addEventListener('click',()=>$(button.dataset.dialog).showModal()));
  document.querySelectorAll('[data-close-dialog]').forEach(button=>button.addEventListener('click',()=>button.closest('dialog').close()));
  $('canvas-main').addEventListener('click',event=>{if(suppressMapClick){suppressMapClick=false;return;}$('map-tooltip').hidden=true;const point=canvasPoint(event);if(!insideForecast(point)){statusText('Outside the forecast area. Select a region between 65–101°E and 6–38°N.');return;}selectRegion(point.lat,point.lon);});
  const mapCanvas=$('canvas-main');
  mapCanvas.addEventListener('pointerdown',event=>{suppressMapClick=false;if(busy||mapCamera.zoom<=1||event.button!==0||!event.isPrimary)return;suppressMapClick=false;mapDrag={id:event.pointerId,x:event.clientX,y:event.clientY,lon:mapCamera.lon,lat:mapCamera.lat,bounds:mapViewport(mapCanvas),moved:false};mapCanvas.setPointerCapture(event.pointerId);});
  mapCanvas.addEventListener('pointermove',event=>{if(!mapDrag||event.pointerId!==mapDrag.id)return;const dx=event.clientX-mapDrag.x,dy=event.clientY-mapDrag.y;if(!mapDrag.moved&&Math.hypot(dx,dy)<5)return;mapDrag.moved=true;$('map-tooltip').hidden=true;const rect=mapCanvas.getBoundingClientRect(),b=mapDrag.bounds;mapCamera.lon=mapDrag.lon-dx/rect.width*(b.east-b.west);mapCamera.lat=mapDrag.lat+dy/rect.height*(b.north-b.south);constrainCamera();paintMap(mapCanvas,mapWorld==='prime'?activeRolloutPrime:activeRolloutAlt,{delta:mapWorld==='difference'&&!!activeRolloutAlt});});
  const endDrag=event=>{if(!mapDrag||event.pointerId!==mapDrag.id)return;suppressMapClick=mapDrag.moved;mapDrag=null;if(mapCanvas.hasPointerCapture(event.pointerId))mapCanvas.releasePointerCapture(event.pointerId);};
  mapCanvas.addEventListener('pointerup',endDrag);mapCanvas.addEventListener('pointercancel',endDrag);mapCanvas.addEventListener('lostpointercapture',endDrag);
  $('canvas-main').addEventListener('mousemove',mapHover);$('canvas-main').addEventListener('mouseleave',()=>$('map-tooltip').hidden=true);
  $('canvas-main').addEventListener('keydown',event=>{const directions={ArrowUp:[1,0],ArrowDown:[-1,0],ArrowLeft:[0,-1],ArrowRight:[0,1]};if(directions[event.key]){event.preventDefault();if(busy)return;const [dr,dc]=directions[event.key];selectedRegion={row:Math.max(0,Math.min(31,selectedRegion.row+dr)),col:Math.max(0,Math.min(35,selectedRegion.col+dc)),name:'Keyboard-selected region',location:'custom'};keepSelectedVisible();updateRegionLabels();clearImpact();renderActiveMaps();statusText('Region moved. Press Enter to calculate its impact.');}else if(event.key==='Enter'){event.preventDefault();selectRegion(6.5+selectedRegion.row,65.5+selectedRegion.col,selectedRegion.name,'custom');}});
  $('horizon').addEventListener('change',()=>{if(activeRolloutPrime&&number('horizon')!==currentSteps)statusText(`Forecast length changed to ${number('horizon')} days. Reload the sample or your data to apply it.`);});
  let resizeTimer;window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{renderActiveMaps();if(activeView==='impact')drawRainChart();},100);});
  updateRegionLabels();updateControls();renderActiveMaps();drawRainChart();loadGeography();loadSurfaces();loadMetadata();
  setInterval(()=>{if(!document.hidden)engineStatus();},15000);
});
