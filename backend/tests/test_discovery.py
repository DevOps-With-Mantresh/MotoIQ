import asyncio
from datetime import datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from app import maps
from app.discovery import INDIA, next_day_time
from app.engine import recommend, scenario
from app.main import app
from app.models import Rider, RouteContext, SelectedPlace

client = TestClient(app)
HOME = {'place_id': 'home', 'label': 'Home area, Bengaluru'}
OFFICE = {'place_id': 'office', 'label': 'Work area, Bengaluru'}
WEEKEND = {'place_id': 'weekend', 'label': 'Weekend destination, Karnataka'}


def request(**updates):
    return {'rider': {'style': 'any', 'favourite_id': 'himalayan450'}, 'home': HOME,
            'office': OFFICE, 'weekend': WEEKEND, 'share_locations': True, **updates}


@pytest.fixture(autouse=True)
def isolate_maps(monkeypatch):
    monkeypatch.delenv('GOOGLE_MAPS_API_KEY', raising=False)
    monkeypatch.delenv('GOOGLE_MAPS_ENABLE_ELEVATION', raising=False)


async def fake_route(client, origin, destination, departure):
    leisure = 'weekend' in (origin.place_id, destination.place_id)
    return {'origin': origin.label, 'destination': destination.label,
            'distance_km': 200 if leisure else 10, 'duration_minutes': 240 if leisure else 30,
            'static_minutes': 240 if leisure else 20, 'traffic_delay_minutes': 0 if leisure else 10,
            'traffic_delay_ratio': 0 if leisure else .5, 'departure_time': departure.isoformat(),
            'source': 'Google Maps', 'travel_mode': 'TWO_WHEELER', 'traffic_status': 'forecast',
            'road_surface': 'unknown', 'road_classes': 'unknown', 'elevation': None, 'warnings': []}


def test_unconfigured_does_not_fabricate_routes():
    response = client.post('/api/discover', json=request())
    assert response.status_code == 503
    assert 'Google Maps' in response.json()['detail']
    assert client.get('/api/health').json()['maps_configured'] is False


def test_consent_and_destination_validation():
    assert client.post('/api/locations/search', json={'query': 'Bengaluru'}).status_code == 422
    for updates in ({'share_locations': False}, {'office': None, 'weekend': None},
                    {'office': HOME}, {'commute_departure': '25:00'}, {'office_days_per_week': 8}):
        assert client.post('/api/discover', json=request(**updates)).status_code == 422


def test_round_trips_drive_mileage_costs_and_scoring(monkeypatch):
    monkeypatch.setenv('GOOGLE_MAPS_API_KEY', 'fake-test-key')
    calls = []
    async def route(*args):
        calls.append((args[1].place_id, args[2].place_id))
        return await fake_route(*args)
    monkeypatch.setattr(maps, 'compute_route', route)
    response = client.post('/api/discover', json=request())
    assert response.status_code == 200
    data = response.json()
    assert set(calls) == {('home', 'office'), ('office', 'home'), ('home', 'weekend'), ('weekend', 'home')}
    assert data['monthly_km'] == 840  # 20 km x 22 workdays + 400 km leisure
    assert data['rider']['commute_km'] == 20
    assert data['rider']['route_context']['traffic_delay_ratio'] == .5
    for item in data['recommendation']['recommendations']:
        assert item['ownership']['monthly_km'] == 840
        assert 'terrain' not in item['components']
        assert 'commute_and_leisure_use' in item['components']
        assert 'traffic_handling_proxy' in item['components']
        assert item['bike']['price'] <= 350000
    assert data['recommendation']['favourite']['eligible'] is False
    more = client.post('/api/discover', json=request(weekend_trips_per_month=2)).json()
    assert more['monthly_km'] == 1240
    assert more['recommendation']['favourite']['ownership']['fuel'] > data['recommendation']['favourite']['ownership']['fuel']


def test_weekend_only_and_missing_traffic(monkeypatch):
    monkeypatch.setenv('GOOGLE_MAPS_API_KEY', 'fake-test-key')
    async def route(*args):
        data = await fake_route(*args)
        data.update(traffic_delay_ratio=None, traffic_delay_minutes=None)
        return data
    monkeypatch.setattr(maps, 'compute_route', route)
    data = client.post('/api/discover', json=request(office=None)).json()
    assert data['monthly_km'] == 400
    assert data['rider']['commute_days'] == 0
    assert data['rider']['route_context']['traffic_delay_ratio'] is None
    assert 'traffic_handling_proxy' not in data['recommendation']['recommendations'][0]['components']


def test_partial_route_failure_never_underestimates_affordability(monkeypatch):
    monkeypatch.setenv('GOOGLE_MAPS_API_KEY', 'fake-test-key')
    async def route(*args):
        if args[1].place_id == 'office':
            raise maps.MapsUnavailable('failed')
        return await fake_route(*args)
    monkeypatch.setattr(maps, 'compute_route', route)
    response = client.post('/api/discover', json=request())
    assert response.status_code == 503
    assert 'recommendation' not in response.json()


def mock_transport(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))
    monkeypatch.setenv('GOOGLE_MAPS_API_KEY', 'fake-test-key')


def test_geocoder_contract_and_no_key_leak(monkeypatch):
    def handler(req):
        assert req.url.host == 'maps.googleapis.com'
        assert req.url.params['components'] == 'country:IN'
        return httpx.Response(200, json={'status': 'OK', 'results': [{'place_id': 'office', 'formatted_address': 'Work area'}]})
    mock_transport(monkeypatch, handler)
    response = client.post('/api/locations/search', json={'query': 'Work area', 'share_locations': True})
    assert response.json()['places'] == [{'place_id': 'office', 'label': 'Work area'}]
    assert 'fake-test-key' not in response.text


@pytest.mark.parametrize('status', ['ZERO_RESULTS', 'REQUEST_DENIED', 'OVER_QUERY_LIMIT'])
def test_geocoder_statuses(monkeypatch, status):
    mock_transport(monkeypatch, lambda req: httpx.Response(200, json={'status': status, 'error_message': 'fake-test-key'}))
    response = client.post('/api/locations/search', json={'query': 'Work area', 'share_locations': True})
    assert response.status_code == (200 if status == 'ZERO_RESULTS' else 503)
    assert 'fake-test-key' not in response.text


@pytest.mark.parametrize('fallback', [False, True])
def test_routes_contract_and_traffic_fallback(monkeypatch, fallback):
    import json
    def handler(req):
        payload = json.loads(req.content)
        assert payload['travelMode'] == 'TWO_WHEELER'
        assert payload['routingPreference'] == 'TRAFFIC_AWARE'
        assert payload['origin'] == {'placeId': 'home'}
        assert payload['departureTime'].endswith('Z')
        assert 'fallbackInfo' in req.headers['X-Goog-FieldMask']
        result = {'routes': [{'distanceMeters': 10000, 'duration': '1800s', 'staticDuration': '1200s'}]}
        if fallback:
            result['fallbackInfo'] = {'routingMode': 'FALLBACK_TRAFFIC_UNAWARE'}
        return httpx.Response(200, json=result)
    mock_transport(monkeypatch, handler)
    async def run():
        async with httpx.AsyncClient() as http:
            return await maps.compute_route(http, SelectedPlace(**HOME), SelectedPlace(**OFFICE), datetime(2026, 12, 2, 9, tzinfo=INDIA))
    data = asyncio.run(run())
    assert data['distance_km'] == 10
    assert data['traffic_delay_minutes'] == (None if fallback else 10)
    assert data['road_surface'] == 'unknown'


@pytest.mark.parametrize('response', [None, {'routes': []}, {'routes': [{'distanceMeters': -1, 'duration': 'NaNs'}]}])
def test_routes_provider_failure_and_malformed_results(monkeypatch, response):
    def handler(req):
        if response is None:
            raise httpx.ReadTimeout('fake-test-key')
        return httpx.Response(200, json=response)
    mock_transport(monkeypatch, handler)
    result = client.post('/api/discover', json=request())
    assert result.status_code == 503
    assert 'fake-test-key' not in result.text


def test_elevation_is_optional_and_never_surface_evidence(monkeypatch):
    mock_transport(monkeypatch, lambda req: httpx.Response(200, json={
        'status': 'OK', 'results': [{'elevation': 800 + i} for i in range(32)]}))
    async def run():
        async with httpx.AsyncClient() as http:
            return await maps.elevation(http, 'abc', 'fake-test-key')
    data = asyncio.run(run())
    assert data['relief_metres'] == 31
    assert 'not road gradient' in data['notice']


def test_next_weekday_and_weekend_times():
    friday = datetime(2026, 12, 4, 19, tzinfo=INDIA)
    assert next_day_time(friday, '09:00').weekday() == 0
    assert next_day_time(friday, '08:00', weekend=True).weekday() == 5


def test_route_scenario_changes_real_mileage_and_no_fake_terrain():
    context = RouteContext(commute_monthly_km=440, leisure_monthly_km=400)
    rider = Rider(terrain_known=False, city=0, highway=0, rough=0, route_context=context,
                  commute_km=20, commute_days=22, weekend_km=400, favourite_id='speed400')
    data = scenario(rider)
    assert data['more_touring']['monthly_total'] > data['baseline']['monthly_total']
    assert 'terrain' not in recommend(rider)['recommendations'][0]['components']
