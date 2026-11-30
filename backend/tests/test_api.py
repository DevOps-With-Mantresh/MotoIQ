import json
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.engine import emi, recommend, ownership
from app.models import Rider
from app.catalog import BY_ID
from app import assistant, providers

@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ('AI_API_KEY','AI_MODEL','OSRM_BASE_URL','ENABLE_OPEN_METEO'): monkeypatch.delenv(k,raising=False)

client=TestClient(app)

def test_health_catalog_and_frontend():
    assert client.get('/api/health').json()['ai_configured'] is False
    assert len(client.get('/api/bikes').json()['bikes'])==12
    assert 'Ride with' in client.get('/').text

def test_emi():
    assert emi(120000,0,12)==10000
    assert emi(0,10,36)==0
    assert emi(230000,10,36)==pytest.approx(7421.45,abs=1)

def test_recommend_budget_and_favourite():
    r=client.post('/api/recommend',json={'budget_inr':200000,'favourite_id':'himalayan450'}).json()
    assert r['recommendations'] and all(x['bike']['price']<=200000 and x['eligible'] for x in r['recommendations'])
    assert r['favourite']['eligible'] is False
    assert 'Exceeds purchase budget' in r['favourite']['cautions']
    assert [x['score'] for x in r['recommendations']]==sorted((x['score'] for x in r['recommendations']),reverse=True)

def test_monthly_cap_and_empty_results():
    r=client.post('/api/recommend',json={'monthly_budget_inr':1000}).json()
    assert r['recommendations']==[]
    assert len(r['excluded'])==12

def test_profile_validation():
    for data in [{'city':10},{'height_cm':0},{'budget_inr':-1},{'pillion':'maybe'}]: assert client.post('/api/recommend',json=data).status_code==422
    assert client.post('/api/recommend',json={'favourite_id':'bad'}).status_code==404

def test_unknown_inseam_not_assumed():
    a=recommend(Rider())['recommendations'][0]
    assert 'seat_reach_proxy' not in a['components']
    b=recommend(Rider(inseam_cm=78))['recommendations'][0]
    assert 'seat_reach_proxy' in b['components']

def test_ownership_monotonic():
    b=BY_ID['speed400']; r=Rider()
    assert ownership(r.model_copy(update={'petrol_inr':150}),b)['monthly_total']>ownership(r,b)['monthly_total']
    assert ownership(r.model_copy(update={'down_payment_inr':500000}),b)['emi']==0

def test_scenarios():
    data=client.post('/api/scenarios',json={'favourite_id':'himalayan450'}).json()
    assert len(data)==5 and not data['baseline']['favourite_eligible'] and data['purchase_budget_plus_50000']['favourite_eligible']

def test_manual_ride_and_gear():
    req={'bike_id':'xpulse','origin':'Bengaluru','destination':'Coorg','distance_km':260,'terrain':'rough','weather':'rain'}
    data=client.post('/api/ride',json=req).json()
    assert data['distance_source']=='user estimate' and data['fuel_litres_estimate']==pytest.approx(6.84)
    assert any('Waterproof' in x for x in data['gear'])
    assert client.post('/api/ride',json={**req,'bike_id':'invalid'}).status_code==404
    assert client.post('/api/ride',json={**req,'distance_km':None}).status_code==422

def test_route_weather_mock(monkeypatch):
    async def route(a,b): return {'distance_km':250,'duration_hours':5,'geometry':{'type':'LineString','coordinates':[[77,12],[76,13]]},'source':'mock'}
    async def weather(c): return {'weather_code':61,'temperature_2m':22,'source':'mock'}
    monkeypatch.setattr(providers,'route',route); monkeypatch.setattr(providers,'weather',weather)
    data=client.post('/api/ride',json={'bike_id':'xpulse','origin':'A','destination':'B','origin_coord':{'lat':12,'lon':77},'destination_coord':{'lat':13,'lon':76}}).json()
    assert data['distance_source']=='provider' and data['weather_used']=='rain' and data['distance_km']==250

def test_provider_failure_fallback(monkeypatch):
    async def fail(*a): raise RuntimeError('unavailable')
    monkeypatch.setattr(providers,'route',fail);monkeypatch.setattr(providers,'weather',fail)
    req={'bike_id':'xpulse','origin':'A','destination':'B','distance_km':100,'origin_coord':{'lat':12,'lon':77},'destination_coord':{'lat':13,'lon':76}}
    data=client.post('/api/ride',json=req).json(); assert len(data['provider_notes'])==2 and data['distance_km']==100

def test_offline_chat():
    data=client.post('/api/chat',json={'rider':{},'question':'What if my budget increases?'}).json()
    assert data['mode']=='deterministic' and 'compare_scenarios' in data['tools']

def test_tool_validation():
    with pytest.raises(ValueError): assistant.execute('not_allowed',Rider(),{})
    with pytest.raises(ValueError): assistant.execute('recommend_bikes',Rider(),{'secret':True})

def test_ai_tool_loop_mock(monkeypatch):
    monkeypatch.setenv('AI_API_KEY','test');monkeypatch.setenv('AI_MODEL','test-model'); sent=[]
    class Resp:
        def __init__(self,v):self.v=v
        def raise_for_status(self):pass
        def json(self):return self.v
    class MockClient:
        def __init__(self,**kw):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*a):pass
        async def post(self,url,headers,json):
            sent.append(__import__('copy').deepcopy(json))
            if len(sent)==1:return Resp({'choices':[{'message':{'content':None,'tool_calls':[{'id':'1','type':'function','function':{'name':'recommend_bikes','arguments':'{}'}}]}}],'usage':{'prompt_tokens':100,'completion_tokens':20}})
            return Resp({'choices':[{'message':{'content':'Based on the estimated shortlist, compare the eligible options.'}}],'usage':{'prompt_tokens':200,'completion_tokens':40}})
    monkeypatch.setattr(assistant.httpx,'AsyncClient',MockClient)
    data=client.post('/api/chat',json={'rider':{},'question':'Which bike?'}).json()
    assert data['mode']=='llm' and data['tools']==['recommend_bikes'] and data['usage']['prompt_tokens']==300
    assert sent[0]['tool_choice']=='required' and sent[1]['messages'][-1]['role']=='tool'
    assert 'recommendations' in json.loads(sent[1]['messages'][-1]['content'])
