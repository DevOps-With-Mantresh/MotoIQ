"""Deterministic provider fixtures for real DOM/HTTP tests; never call Google."""
import os
from app import maps


async def search(query):
    return [{'place_id': query.lower().split()[0], 'label': query + ', Bengaluru, India'}]


async def route(client, origin, destination, departure):
    return {'origin': origin.label, 'destination': destination.label,
            'distance_km': 12, 'duration_minutes': 40, 'static_minutes': 25,
            'traffic_delay_minutes': 15, 'traffic_delay_ratio': .6,
            'departure_time': departure.isoformat(), 'source': 'Google Maps',
            'travel_mode': 'TWO_WHEELER', 'traffic_status': 'forecast',
            'road_surface': 'unknown', 'road_classes': 'unknown', 'elevation': None, 'warnings': []}


def configure():
    os.environ['GOOGLE_MAPS_API_KEY'] = 'mock-browser-only'
    maps.search = search
    maps.compute_route = route


def complete_discovery(page):
    from playwright.sync_api import expect
    expect(page.locator('#profile-form input[name=city]')).to_have_count(0)
    expect(page.locator('#profile-form input[name=commute_km]')).to_have_count(0)
    expect(page.locator('#profile-options')).not_to_have_attribute('open', '')
    page.locator('#share-locations').check()
    for key, query in [('home', 'Indiranagar'), ('office', 'Manyata')]:
        page.locator('#' + key + '_query').fill(query)
        page.locator('#' + key + '_query').locator('..').get_by_role('button').click()
        expect(page.locator('#' + key + '_place')).to_be_visible()
        page.locator('#' + key + '_place').select_option('0')
    page.locator('#profile-options summary').click()
    page.locator('#favourite_id').select_option('himalayan450')
    page.locator('#profile-form button[type=submit]').click()
    expect(page.locator('#results')).to_be_visible()
    expect(page.locator('#route-summary')).to_contain_text('528 km')
    expect(page.locator('#route-summary')).to_contain_text('15 min')
    expect(page.locator('#route-summary')).to_contain_text('unknown')
    expect(page.locator('#favourite')).to_contain_text('Over budget')
    expect(page.locator('#scenarios')).to_contain_text('baseline')
