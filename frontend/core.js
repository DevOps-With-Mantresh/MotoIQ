export const defaults={height_cm:180,weight_kg:85,inseam_cm:null,experience:'intermediate',budget_inr:350000,monthly_budget_inr:15000,commute_km:32,commute_days:22,weekend_km:400,city:60,highway:30,rough:10,style:'classic',pillion:false,favourite_id:null,down_payment_inr:120000,loan_months:36,interest_pct:10,petrol_inr:105};
export const money=v=>v==null?'—':new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0}).format(v);
export function profileFrom(form){const data={...defaults};for(const [key,value] of form.entries()){if(!(key in defaults))continue;data[key]=key==='pillion'?value==='true':key==='inseam_cm'?(value===''?null:Number(value)):key==='favourite_id'?(value||null):typeof defaults[key]==='number'?Number(value):value;}if(data.city+data.highway+data.rough!==100)throw Error('City, highway and rough terrain must total 100%.');return data;}
export function coordsFrom(form){const keys=['origin_lat','origin_lon','destination_lat','destination_lon'];const values=keys.map(k=>form.get(k));if(values.every(v=>v==null||v===''))return {};if(values.some(v=>v==null||v===''))throw Error('Enter all four coordinates or leave them blank.');return {origin_coord:{lat:Number(values[0]),lon:Number(values[1])},destination_coord:{lat:Number(values[2]),lon:Number(values[3])}};}

// Route-first onboarding deliberately sends no fabricated distance or terrain mix.
export const discoveryDefaults={...defaults,height_cm:null,weight_kg:null,style:'any',commute_km:0,commute_days:0,weekend_km:0,city:0,highway:0,rough:0,terrain_known:false,route_context:null};
export function discoveryRiderFrom(form){
  const data={...discoveryDefaults};
  const optionalNumbers=new Set(['height_cm','weight_kg','inseam_cm']);
  const derived=new Set(['commute_km','commute_days','weekend_km','city','highway','rough','terrain_known','route_context']);
  for(const [key,value] of form.entries()){
    if(!(key in data)||derived.has(key))continue;
    if(key==='pillion')data[key]=value==='true';
    else if(optionalNumbers.has(key))data[key]=value===''?null:Number(value);
    else if(key==='favourite_id')data[key]=value||null;
    else if(typeof defaults[key]==='number')data[key]=Number(value);
    else data[key]=value;
  }
  return data;
}

export function discoveryFrom(form,places){
  if(form.get('share_locations')!=='on')throw Error('Allow Google Maps to process your searches and routes first.');
  if(!places.home)throw Error('Find and select your starting area.');
  if(!places.office&&!places.weekend)throw Error('Add an office or weekend destination.');
  return {rider:discoveryRiderFrom(form),home:places.home,office:places.office||null,weekend:places.weekend||null,
    office_days_per_week:Number(form.get('office_days_per_week')??5),
    weekend_trips_per_month:Number(form.get('weekend_trips_per_month')??1),
    commute_departure:form.get('commute_departure')||'09:00',commute_return:form.get('commute_return')||'18:00',share_locations:true};
}
