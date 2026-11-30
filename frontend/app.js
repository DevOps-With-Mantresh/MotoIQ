import {defaults,money,coordsFrom,discoveryDefaults,discoveryRiderFrom,discoveryFrom} from './core.js';
const $=id=>document.getElementById(id);const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
let catalog=[];let profile={...discoveryDefaults};let analyzedRider=null;let revision=0;let mapsConfigured=false;
const places={};const locationControls={};
try{const stored=JSON.parse(localStorage.getItem('motoiq-profile')||'{}');for(const key of Object.keys(discoveryDefaults)){if(key in stored)profile[key]=stored[key]}}catch{}
function invalidate(){revision++;analyzedRider=null;$('results').hidden=true;$('chat-result').hidden=true;}

async function api(path,data){const res=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});const json=await res.json();if(!res.ok)throw Error(typeof json.detail==='string'?json.detail:JSON.stringify(json.detail));return json;}
function error(e){$('error').textContent=e.message||String(e);$('error').hidden=false;setTimeout(()=>$('error').hidden=true,7000)}
function field(container,name,label,value,opts={}){const wrap=node('div',undefined,'field');const l=node('label',label);l.htmlFor=name;const el=document.createElement(opts.choices?'select':'input');el.name=name;el.id=name;if(opts.choices){for(const choice of opts.choices){const [v,t]=Array.isArray(choice)?choice:[choice,choice];const o=node('option',t);o.value=v;el.append(o)}}else{el.type=opts.type||'number';for(const k of ['min','max','step','required','placeholder','maxLength'])if(opts[k]!==undefined)el[k]=opts[k];}el.value=value??'';wrap.append(l,el);container.append(wrap);return el;}
function renderProfile(){
  const basic=$('profile-fields'),extra=$('profile-extras');basic.replaceChildren();extra.replaceChildren();
  const num=(c,n,l,min,max,step=1,required=true)=>field(c,n,l,profile[n],{min,max,step,required});
  const choice=(c,n,l,choices)=>field(c,n,l,String(profile[n]??''),{choices});
  num(basic,'height_cm','Height (cm, optional)',140,215,1,false);
  num(basic,'weight_kg','Weight (kg, optional)',40,180,1,false);
  choice(basic,'experience','Riding experience',['beginner','intermediate','experienced']);
  num(basic,'budget_inr','Purchase budget (₹)',50000,3000000);
  choice(extra,'pillion','Usually riding with someone?',[['false','No'],['true','Yes']]);
  choice(extra,'style','Preferred style',['any','classic','adventure','roadster','sport']);
  choice(extra,'favourite_id','A bike you already like',[['','None'],...catalog.map(b=>[b.id,b.name])]);
  num(extra,'inseam_cm','Inseam (cm, optional)',55,110,1,false);
  num(extra,'monthly_budget_inr','Monthly ownership limit (₹)',1000,200000);
  num(extra,'down_payment_inr','Down payment (₹)',0,3000000);
  num(extra,'loan_months','Loan term (months)',12,84);
  num(extra,'interest_pct','Interest assumption (%)',0,30,.1);
  num(extra,'petrol_inr','Petrol assumption (₹ / litre)',50,250,.1);
  const schedule=$('schedule-fields');schedule.replaceChildren();
  field(schedule,'office_days_per_week','Office days / week',5,{min:0,max:7,required:true});
  field(schedule,'weekend_trips_per_month','Weekend trips / month',1,{min:0,max:8,required:true});
  field(schedule,'commute_departure','Leave for work (India time)','09:00',{type:'time',required:true});
  field(schedule,'commute_return','Leave work (India time)','18:00',{type:'time',required:true});
  updateFinanceNote();
}
function updateFinanceNote(){
  const p=discoveryRiderFrom(new FormData($('profile-form')));
  $('finance-assumptions').textContent=`Cost assumptions: ${money(p.down_payment_inr)} down, ${p.loan_months} months at ${p.interest_pct}%, petrol ${money(p.petrol_inr)}/L. Monthly limit: ${money(p.monthly_budget_inr)}. Adjust above.`;
}
function saveProfile(){
  profile=discoveryRiderFrom(new FormData($('profile-form')));
  // Only user inputs/defaults. Never persist Google's place results, route data or derived mileage.
  try{localStorage.setItem('motoiq-profile',JSON.stringify(profile))}catch{}
}
function currentProfile(){
  if(!analyzedRider)throw Error('Analyze your current routes first so the copilot uses your actual riding plan.');
  return analyzedRider;
}
function renderLocations(){
  const container=$('location-fields');container.replaceChildren();
  for(const [key,label,hint] of [['home','Starting area','e.g. Indiranagar, Bengaluru'],['office','Office / work location (optional)','e.g. Manyata Tech Park, Bengaluru'],['weekend','Weekend or long-ride destination (optional)','e.g. Madikeri, Karnataka']]){
    const input=field(container,key+'_query',label,'',{type:'text',maxLength:200,placeholder:hint,required:key==='home'});
    const wrap=input.parentElement,button=node('button','Find location','secondary');button.type='button';
    const select=node('select');select.id=key+'_place';select.setAttribute('aria-label',`Choose ${label.toLowerCase()}`);select.hidden=true;
    const feedback=node('p','','muted');feedback.setAttribute('role','status');
    locationControls[key]={input,select,feedback,button};
    input.addEventListener('input',()=>{delete places[key];select.hidden=true;select.replaceChildren();feedback.textContent='';});
    button.addEventListener('click',()=>searchLocation(key).catch(error));
    select.addEventListener('change',()=>{const choices=locationControls[key].choices||[];places[key]=choices[Number(select.value)];invalidate();});
    wrap.append(button,select,feedback);
  }
}
async function searchLocation(key){
  const control=locationControls[key],query=control.input.value.trim();
  if(!$('share-locations').checked)throw Error('Allow Google Maps to process your location search first.');
  if(!mapsConfigured)throw Error('Location analysis needs a Google Maps connection. Your profile can still be saved.');
  if(query.length<3)throw Error('Enter an area or landmark with its city.');
  const requestRevision=revision;control.button.disabled=true;control.feedback.textContent='Finding matching places…';
  try{
    const result=await api('locations/search',{query,share_locations:true});
    if(requestRevision!==revision){control.feedback.textContent='Inputs changed. Search again to confirm this location.';return;}
    control.choices=result.places;control.select.replaceChildren();
    const placeholder=node('option','Choose the matching place');placeholder.value='';placeholder.disabled=true;placeholder.selected=true;control.select.append(placeholder);
    result.places.forEach((place,index)=>{const option=node('option',place.label);option.value=String(index);control.select.append(option);});
    control.select.hidden=!result.places.length;
    control.feedback.textContent=result.places.length?'Select a match to confirm the location.':'No matches. Try a nearby landmark and city.';
    if(result.places.length)control.select.focus();
  }catch(err){control.feedback.textContent='Search unavailable. Try again.';throw err;}
  finally{control.button.disabled=false;}
}
function renderRoutes(data){
  const out=$('route-summary');out.hidden=false;
  out.replaceChildren(node('h3','What your routes tell us'),node('p','Google Maps','maps-attribution'),metric('Planned riding / month',`${data.monthly_km.toLocaleString('en-IN')} km`));
  const names={commute_out:'To work',commute_back:'Back home',weekend_out:'Weekend outbound',weekend_back:'Weekend return'};
  for(const [key,route] of Object.entries(data.routes)){
    const row=node('div',undefined,'route-row');row.append(node('h4',names[key]),node('p',`${route.origin} → ${route.destination}`),
      metric('Route distance',`${route.distance_km} km`),metric('Forecast journey',`${route.duration_minutes} min`),
      metric('Traffic delay vs baseline',route.traffic_delay_minutes==null?'Unavailable':`${route.traffic_delay_minutes} min`));
    row.append(node('p',`Departure: ${new Date(route.departure_time).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST`,'muted'));
    if(route.elevation)row.append(metric('Sampled elevation range',`${route.elevation.min_metres}–${route.elevation.max_metres} m`),node('p',route.elevation.notice,'muted'));
    for(const warning of route.warnings)row.append(node('p',warning,'muted'));
    out.append(row);
  }
  out.append(node('p','Road types, surface quality and potholes: unknown. No terrain percentages were assumed.','muted'));
  const detail=node('details'),summary=node('summary','Schedule and calculation assumptions'),list=node('ul');
  data.assumptions.forEach(text=>list.append(node('li',text)));detail.append(summary,list);out.append(detail);
  out.append(node('p','Motorcycle routing is in beta and may miss suitable roads. Verify restrictions and conditions.','muted'));
}
function metric(l,v){const r=node('div',undefined,'metric');r.append(node('span',l),node('strong',v));return r;}
function bikeCard(item,fav=false){const card=node('article',undefined,'bike-card');card.append(node('div',fav?'DREAM BIKE AUDIT':item.bike.style.toUpperCase(),'eyebrow'),node('h3',item.bike.name),node('div',`${item.score}/100`,'score'),metric('Illustrative on-road price',money(item.bike.price)),metric('Monthly ownership',money(item.ownership.monthly_total)),metric('EMI',money(item.ownership.emi)),metric('Fuel / month',money(item.ownership.fuel)),metric('Loan-term cash outlay',money(item.ownership.loan_term_total)),metric('Budget eligibility',item.eligible?'Within both limits':'Over budget'));for(const [k,v] of Object.entries(item.components)){card.append(metric(({commute_and_leisure_use:'Fit for your riding routine',traffic_handling_proxy:'Handling in traffic (estimate)',handling:'Low-speed handling',financial:'Affordability',style:'Style preference',seat_reach_proxy:'Seat reach (estimate)',pillion:'Pillion suitability',terrain:'Terrain preference fit'})[k]||k.replaceAll('_',' '),`${v.score}/100`));const bar=node('div',undefined,'bar');const fill=node('i');fill.style.width=`${Math.max(0,Math.min(100,v.score))}%`;bar.append(fill);card.append(bar);}const list=node('ul',undefined,'cautions');item.cautions.forEach(t=>list.append(node('li',t)));card.append(list);for(const reason of item.route_reasons||[])card.append(node('p',reason,'muted'));return card;}
function renderRank(data){$('results').hidden=false;$('result-summary').textContent=`${data.recommendations.length} eligible · ${data.excluded.length} excluded`;$('ranking').replaceChildren(...data.recommendations.slice(0,6).map(x=>bikeCard(x)));if(!data.recommendations.length)$('ranking').append(node('p','No eligible motorcycle. Try the scenario analysis before increasing your budget.'));$('favourite').hidden=!data.favourite;$('favourite').replaceChildren();if(data.favourite)$('favourite').append(bikeCard(data.favourite,true));$('excluded').replaceChildren(...data.excluded.map(x=>node('p',`${x.bike.name}: ${x.cautions.filter(t=>t.includes('budget')).join('; ')}`)));$('method').textContent=data.method;}
function renderScenarios(data){const t=node('table'),head=node('tr');['Scenario','Best eligible bike','Monthly cost','Favourite eligible'].forEach(x=>head.append(node('th',x)));const thead=node('thead');thead.append(head);t.append(thead);const body=node('tbody');for(const [k,v] of Object.entries(data)){const tr=node('tr');[(k==='more_touring'&&analyzedRider?.route_context?'50% more weekend km':k.replaceAll('_',' ')),v.best||'None',money(v.monthly_total),v.favourite_eligible==null?'—':v.favourite_eligible?'Yes':'No'].forEach(x=>tr.append(node('td',x)));body.append(tr);}t.append(body);$('scenarios').replaceChildren(t);}
function bind(id,fn){$(id).addEventListener('submit',async e=>{e.preventDefault();const btn=e.submitter;btn.disabled=true;try{await fn(new FormData(e.target))}catch(err){error(err)}finally{btn.disabled=false}})}
bind('profile-form',async f=>{
  saveProfile();invalidate();const requestRevision=revision;
  try{
    for(const key of ['home','office','weekend']){
      if(locationControls[key].input.value.trim()&&!places[key]){
        await searchLocation(key);
        throw Error('Choose the matching location, then analyze your routes.');
      }
    }
    const request=discoveryFrom(f,places);
    $('analysis-progress').textContent='Checking motorcycle routes and traffic, then calculating your shortlist…';
    const result=await api('discover',request);
    if(requestRevision!==revision)return;
    analyzedRider=result.rider;renderRank(result.recommendation);renderRoutes(result);renderScenarios(result.scenarios);
    if(result.recommendation.recommendations[0])$('bike_id').value=result.recommendation.recommendations[0].bike.id;
    $('results').scrollIntoView({behavior:'smooth'});
  }finally{$('analysis-progress').textContent='';}
});
$('profile-form').addEventListener('input',()=>{invalidate();updateFinanceNote();});
$('profile-form').addEventListener('change',()=>invalidate());
$('reset').addEventListener('click',()=>{
  invalidate();profile={...discoveryDefaults};for(const key of Object.keys(places))delete places[key];
  try{localStorage.removeItem('motoiq-profile')}catch{}
  $('share-locations').checked=false;renderProfile();renderLocations();$('route-summary').replaceChildren();
});
function renderRideFields(){const c=$('ride-fields');field(c,'bike_id','Motorcycle',catalog[0]?.id,{choices:catalog.map(b=>[b.id,b.name])});field(c,'origin','Origin','Bengaluru',{type:'text',required:true,maxLength:100});field(c,'destination','Destination','Coorg',{type:'text',required:true,maxLength:100});field(c,'distance_km','Planned distance (km)',260,{min:1,max:10000,step:.1});field(c,'terrain','Terrain','mixed',{choices:['city','highway','rough','mixed','hills']});field(c,'weather','Weather assumption','unknown',{choices:['unknown','dry','rain','heat']});for(const [k,l,m] of [['origin_lat','Origin latitude',90],['origin_lon','Origin longitude',180],['destination_lat','Destination latitude',90],['destination_lon','Destination longitude',180]])field($('coords'),k,l,'',{min:-m,max:m,step:'any'});}
function drawRoute(geometry){const points=geometry?.coordinates;if(!Array.isArray(points)||points.length<2)return null;const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);const scale=Math.min(350/Math.max(maxX-minX,.00001),130/Math.max(maxY-minY,.00001));const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 400 170');svg.setAttribute('width','100%');svg.setAttribute('aria-label','Schematic route geometry, not a navigational map');const p=document.createElementNS(svg.namespaceURI,'polyline');p.setAttribute('points',points.map(([x,y])=>`${25+(x-minX)*scale},${145-(y-minY)*scale}`).join(' '));p.setAttribute('fill','none');p.setAttribute('stroke','#c4fd76');p.setAttribute('stroke-width','3');svg.append(p);return svg;}
bind('ride-form',async f=>{const req={bike_id:f.get('bike_id'),origin:f.get('origin'),destination:f.get('destination'),distance_km:f.get('distance_km')?Number(f.get('distance_km')):null,terrain:f.get('terrain'),weather:f.get('weather'),...coordsFrom(f)};const r=await api('ride',req),out=$('ride-result');out.hidden=false;out.replaceChildren(node('h3',`${req.origin} → ${req.destination}`),metric('Distance',r.distance_km==null?'Unavailable':`${r.distance_km} km (${r.distance_source})`),metric('Terrain match (heuristic)',`${r.terrain_rating}/100`),metric('Estimated fuel',r.fuel_litres_estimate==null?'—':`${r.fuel_litres_estimate} L`),metric('Conservative range',`${r.conservative_range_km} km`),metric('Weather used',r.weather_used));if(r.route){out.append(metric('Driving duration estimate',`${r.route.duration_hours.toFixed(1)} hours`),node('p',r.route.source,'muted'));const svg=drawRoute(r.route.geometry);if(svg)out.append(svg);}if(r.weather)out.append(node('p',`${r.weather.source} · ${r.weather.temperature_2m} °C`,'muted'));const a=node('a','Open route in Google Maps (external)');a.href=`https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(req.origin)}&destination=${encodeURIComponent(req.destination)}&travelmode=driving`;a.target='_blank';a.rel='noopener noreferrer';out.append(a,node('h3','Suggested gear'));const ul=node('ul');r.gear.forEach(x=>ul.append(node('li',x)));out.append(ul);[...r.warnings,...r.provider_notes].forEach(x=>out.append(node('p',x,'muted')));});
bind('chat-form',async()=>{const requestRevision=revision;const r=await api('chat',{rider:currentProfile(),question:$('question').value}),out=$('chat-result');if(requestRevision!==revision)return;out.hidden=false;out.replaceChildren(node('div',r.mode==='llm'?'LIVE AI / TOOL CALLING':'OFFLINE / RULE ENGINE','eyebrow'),node('p',r.answer,'result-text'),node('p',`Tools: ${r.tools.join(', ')} · ${r.provider_status}`,'muted'));if(r.usage)out.append(node('p',`Tokens: ${r.usage.prompt_tokens} input / ${r.usage.completion_tokens} output`,'muted'));});
try{const [b,h]=await Promise.all([api('bikes'),api('health')]);catalog=b.bikes;mapsConfigured=Boolean(h.maps_configured);$('maps-status').textContent=mapsConfigured?'Location lookup and traffic-aware motorcycle routes are connected.':'Location analysis is not connected yet. A server-side Google Maps key is needed; distances and traffic will not be guessed.';$('notice').textContent=b.notice;$('status').textContent=h.ai_configured?'AI configured':'Offline engine';renderProfile();renderLocations();renderRideFields();}catch(e){error(e);$('status').textContent='API unavailable';renderProfile();renderLocations();}
