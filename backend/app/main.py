from pathlib import Path
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .models import Rider, Ride, Chat, LocationSearch, Discovery
from .catalog import BIKES, BY_ID, NOTICE
from .engine import recommend, scenario, ride_plan
from . import providers, assistant, maps, discovery

app=FastAPI(title='MotoIQ API',version='0.1.0')
origins=[x.strip() for x in os.getenv('CORS_ORIGINS','').split(',') if x.strip()]
if origins: app.add_middleware(CORSMiddleware,allow_origins=origins,allow_methods=['GET','POST'],allow_headers=['Content-Type'])

def validate_fav(r):
    if r.favourite_id and r.favourite_id not in BY_ID: raise HTTPException(404,'Unknown favourite motorcycle')

@app.get('/api/health')
def health(): return {'status':'ok','version':'0.1.0','ai_configured':bool(os.getenv('AI_API_KEY') and os.getenv('AI_MODEL')),'route_configured':bool(os.getenv('OSRM_BASE_URL')),'maps_configured':maps.configured(),'weather_configured':os.getenv('ENABLE_OPEN_METEO','false').lower()=='true'}

@app.post('/api/locations/search')
async def location_search(req:LocationSearch):
    if not req.share_locations:
        raise HTTPException(422,'Allow Google Maps to process your location search first')
    try:
        return {'places':await maps.search(req.query),'source':'Google Maps'}
    except maps.MapsUnavailable as exc:
        raise HTTPException(503,str(exc)) from None

@app.post('/api/discover')
async def discover(req:Discovery):
    validate_fav(req.rider)
    try:
        return await discovery.discover(req)
    except maps.MapsUnavailable as exc:
        raise HTTPException(503,str(exc)) from None
@app.get('/api/bikes')
def bikes(): return {'bikes':BIKES,'notice':NOTICE}
@app.post('/api/recommend')
def rankings(r:Rider):
    validate_fav(r); return recommend(r)
@app.post('/api/scenarios')
def scenarios(r:Rider):
    validate_fav(r); return scenario(r)
@app.post('/api/chat')
async def chat(req:Chat):
    validate_fav(req.rider); return await assistant.ask(req.rider,req.question)
@app.post('/api/ride')
async def ride(req:Ride):
    if req.bike_id not in BY_ID: raise HTTPException(404,'Unknown motorcycle')
    route=None; weather=None; notes=[]
    if req.origin_coord:
        try: route=await providers.route(req.origin_coord,req.destination_coord)
        except Exception: notes.append('Routing provider failed; using manual distance if available.')
        try: weather=await providers.weather(req.destination_coord)
        except Exception: notes.append('Weather provider failed; using manual weather preference.')
    distance=route['distance_km'] if route else req.distance_km
    plan=ride_plan(req,BY_ID[req.bike_id],distance,weather)
    return {**plan,'route':route,'weather':weather,'distance_source':'provider' if route else 'user estimate' if distance else 'unavailable','provider_notes':notes,'notice':NOTICE}

frontend=Path(__file__).resolve().parents[2]/'frontend'
if frontend.is_dir(): app.mount('/',StaticFiles(directory=frontend,html=True),name='frontend')
