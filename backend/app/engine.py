from .catalog import BIKES, BY_ID, NOTICE
from .models import Rider, Ride

def emi(principal, annual_rate, months):
    rate = annual_rate / 1200
    return principal / months if not rate else principal * rate / (1 - (1 + rate)**(-months))

def ownership(r: Rider, b):
    km = r.commute_km*r.commute_days + r.weekend_km
    down = min(r.down_payment_inr,b['price'])
    payment = emi(b['price']-down,r.interest_pct,r.loan_months)
    fuel = km/b['mileage']*r.petrol_inr
    service = 350+km*0.45
    insurance = b['price']*.025/12
    running = fuel+service+insurance
    return {k:round(v,2) for k,v in {'monthly_km':km,'down_payment':down,'emi':payment,'fuel':fuel,'maintenance_reserve':service,'insurance_reserve':insurance,'monthly_total':payment+running,'loan_term_total':down+(payment+running)*r.loan_months}.items()}

def evaluate(r,b):
    costs=ownership(r,b)
    # Inseam is a weak proxy: seat width/suspension/boots also matter. Missing measurement stays unknown.
    reach = None if r.inseam_cm is None else max(25,min(100,100-max(0,b['seat']/10-r.inseam_cm)*5))
    handling=max(40, min(100, 100-max(0,b['kg']-150)*(0.65 if r.experience=='beginner' else .35)))
    terrain=(r.city*b['city']+r.highway*b['highway']+r.rough*b['rough'])/100
    financial=min(100,100*r.budget_inr/b['price'],100*r.monthly_budget_inr/max(1,costs['monthly_total']))
    style=100 if r.style in ('any',b['style']) else 55
    parts={'handling':(handling,15),'financial':(financial,20),'style':(style,10)}
    route_reasons=[]
    if r.route_context:
        context=r.route_context
        total=context.commute_monthly_km+context.leisure_monthly_km
        if total:
            commute_share=context.commute_monthly_km/total
            usage=commute_share*b['city']+(1-commute_share)*b['highway']
            parts['commute_and_leisure_use']=(usage,45)
            route_reasons.append(f"{commute_share:.0%} of planned distance is commuting. Everyday/touring catalog ratings are weighted by usage, not inferred road types.")
        if context.traffic_delay_ratio is not None and context.traffic_delay_ratio>0:
            parts['traffic_handling_proxy']=(handling,min(15,context.traffic_delay_ratio*30))
            route_reasons.append('Forecast traffic delay adds weight to the bike-weight/experience handling proxy; actual comfort and engine heat are unverified.')
    elif r.terrain_known:
        parts['terrain']=(terrain,45)
    if reach is not None: parts['seat_reach_proxy']=(reach,10)
    if r.pillion: parts['pillion']=(b['pillion'],10)
    score=sum(v*w for v,w in parts.values())/sum(w for v,w in parts.values())
    reasons=[]
    if b['price']>r.budget_inr: reasons.append('Exceeds purchase budget')
    if costs['monthly_total']>r.monthly_budget_inr: reasons.append('Exceeds monthly ownership budget')
    if reach is None: reasons.append('Inseam missing; seat reach not scored')
    elif reach<75: reasons.append('Seat reach may be challenging; test ride required')
    if r.rough>=25 and b['rough']<60: reasons.append('Rough-road capability is a compromise')
    if r.experience=='beginner' and b['kg']>=190: reasons.append('Heavy motorcycle; practise low-speed control')
    reasons.append('Payload capacity, rider weight, posture and real-world comfort require verification')
    if not r.terrain_known: reasons.append('Road surface and road classes are unknown; no terrain match has been scored')
    return {'bike':b,'score':round(score,1),'components':{k:{'score':round(v,1),'weight':w} for k,(v,w) in parts.items()},'eligible':b['price']<=r.budget_inr and costs['monthly_total']<=r.monthly_budget_inr,'ownership':costs,'cautions':reasons,'route_reasons':route_reasons}

def recommend(r):
    ranked=sorted((evaluate(r,b) for b in BIKES),key=lambda x:(-x['score'],x['bike']['id']))
    eligible=[x for x in ranked if x['eligible']]
    favourite=next((x for x in ranked if x['bike']['id']==r.favourite_id),None)
    method='Weighted heuristic: terrain 45, handling 15, finance 20, style 10, inseam proxy 10 when provided, pillion 10 when needed; renormalized. Hard purchase and monthly limits.'
    if r.route_context:
        method='Route-based usage heuristic: commute/leisure mileage weights catalog everyday/touring ratings (45). Handling 15, finance 20, style 10; optional inseam/pillion 10 each. Forecast traffic delay adds up to 15 handling weight. Renormalized; hard budget limits. No inferred road-type or surface score. Catalog ratings remain illustrative.'
    return {'recommendations':eligible,'excluded':[x for x in ranked if not x['eligible']],'favourite':favourite,'notice':NOTICE,'method':method}

def scenario(r):
    cases={'baseline':r,'purchase_budget_plus_50000':r.model_copy(update={'budget_inr':r.budget_inr+50000}),'more_touring':r.model_copy(update={'city':30,'highway':60,'rough':10}),'petrol_plus_20_percent':r.model_copy(update={'petrol_inr':r.petrol_inr*1.2}),'with_pillion':r.model_copy(update={'pillion':True})}
    if r.route_context:
        context=r.route_context.model_copy(update={'leisure_monthly_km':r.weekend_km*1.5})
        cases['more_touring']=r.model_copy(update={'weekend_km':r.weekend_km*1.5,'route_context':context})
    out={}
    for key,profile in cases.items():
        result=recommend(profile); best=next(iter(result['recommendations']),None); fav=result['favourite']
        out[key]={'best':best['bike']['name'] if best else None,'score':best['score'] if best else None,'monthly_total':best['ownership']['monthly_total'] if best else None,'favourite_score':fav['score'] if fav else None,'favourite_eligible':fav['eligible'] if fav else None}
    return out

def gear(terrain='mixed',weather='unknown'):
    items=['Certified full-face helmet (verify applicable BIS certification)','Armoured jacket and abrasion-resistant trousers','Full-finger riding gloves','Over-ankle motorcycle boots']
    if weather in ('rain','unknown'): items+=['Waterproof outer layer and dry bags; avoid flooded roads']
    if weather=='heat': items+=['Ventilated protective gear and hydration']
    if terrain in ('rough','hills','mixed'): items+=['Basic repair kit, first-aid kit and offline navigation']
    return items

def ride_plan(req:Ride, b, distance, weather=None):
    terrain_score=b['rough'] if req.terrain=='rough' else b['city'] if req.terrain=='city' else b['highway'] if req.terrain=='highway' else round((b['highway']+b['rough'])/2)
    # Conservative planning range; not a guaranteed range or a fuel-stop location.
    reserve_range=b['tank']*b['mileage']*.7
    effective_weather=req.weather
    if effective_weather=='unknown' and weather and weather.get('weather_code') is not None:
        code=weather['weather_code']; effective_weather='rain' if code>=51 else 'heat' if (weather.get('temperature_2m') or 0)>=35 else 'dry' if code<=3 else 'unknown'
    return {'distance_km':round(distance,1) if distance is not None else None,'terrain_rating':terrain_score,'fuel_litres_estimate':round(distance/b['mileage'],2) if distance is not None else None,'conservative_range_km':round(reserve_range),'gear':gear(req.terrain,effective_weather),'weather_used':effective_weather,'warnings':['Terrain is user-reported, not live surface or closure data.','Check road legality, closures, weather alerts, fuel availability and rest stops independently.','Range is estimated; do not plan to exhaust the tank.']+(['Rain: reassess route; avoid flooding and postpone in severe conditions.'] if effective_weather=='rain' else [])}
