import os
import httpx

async def route(a,b):
    base=os.getenv('OSRM_BASE_URL','').rstrip('/')
    if not base: return None
    async with httpx.AsyncClient(timeout=8) as client:
        res=await client.get(f'{base}/route/v1/driving/{a.lon},{a.lat};{b.lon},{b.lat}',params={'overview':'simplified','geometries':'geojson','steps':'false'})
        res.raise_for_status(); data=res.json(); r=data['routes'][0]
        return {'distance_km':r['distance']/1000,'duration_hours':r['duration']/3600,'geometry':r['geometry'],'source':'OSRM driving profile (not motorcycle-specific)'}

async def weather(coord):
    if os.getenv('ENABLE_OPEN_METEO','false').lower()!='true': return None
    async with httpx.AsyncClient(timeout=8) as client:
        res=await client.get('https://api.open-meteo.com/v1/forecast',params={'latitude':coord.lat,'longitude':coord.lon,'current':'temperature_2m,weather_code,wind_speed_10m,precipitation','timezone':'auto'})
        res.raise_for_status(); data=res.json()
        return {**data['current'],'source':'Open-Meteo current conditions at destination only; not a trip forecast'}
