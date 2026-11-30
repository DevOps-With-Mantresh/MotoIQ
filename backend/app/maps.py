"""Bounded Google Maps adapters. No keys, provider payloads or location logs in responses."""
import math
import os
import re
from datetime import datetime, timezone

import httpx


class MapsUnavailable(Exception):
    pass


def configured() -> bool:
    return bool(os.getenv('GOOGLE_MAPS_API_KEY', '').strip())


def api_key() -> str:
    key = os.getenv('GOOGLE_MAPS_API_KEY', '').strip()
    if not key:
        raise MapsUnavailable('Location analysis needs a Google Maps connection. No route has been estimated.')
    return key


def number(value, minimum=0):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < minimum:
        raise ValueError('Invalid provider number')
    return float(value)


def seconds(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d+(?:\.\d+)?s', value):
        raise ValueError('Invalid provider duration')
    return number(float(value[:-1]))


async def search(query: str) -> list[dict]:
    key = api_key()
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
            response = await client.get('https://maps.googleapis.com/maps/api/geocode/json', params={
                'address': query.strip(), 'components': 'country:IN', 'language': 'en', 'key': key,
            })
            response.raise_for_status()
            data = response.json()
        if data.get('status') == 'ZERO_RESULTS':
            return []
        if data.get('status') != 'OK':
            raise ValueError('Geocoding unsuccessful')
        from .models import SelectedPlace
        return [SelectedPlace(place_id=item['place_id'], label=item['formatted_address']).model_dump()
                for item in data['results'][:5]]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise MapsUnavailable('Location search is unavailable. Check the Maps connection or try again.') from exc


async def compute_route(client, origin, destination, departure: datetime) -> dict:
    key = api_key()
    fields = 'routes.distanceMeters,routes.duration,routes.staticDuration,routes.warnings,fallbackInfo'
    elevation_enabled = os.getenv('GOOGLE_MAPS_ENABLE_ELEVATION', 'false').lower() == 'true'
    if elevation_enabled:
        fields += ',routes.polyline.encodedPolyline'
    try:
        response = await client.post('https://routes.googleapis.com/directions/v2:computeRoutes',
            headers={'X-Goog-Api-Key': key, 'X-Goog-FieldMask': fields}, json={
                'origin': {'placeId': origin.place_id},
                'destination': {'placeId': destination.place_id},
                'travelMode': 'TWO_WHEELER',
                'routingPreference': 'TRAFFIC_AWARE',
                'departureTime': departure.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z'),
                'computeAlternativeRoutes': False, 'languageCode': 'en', 'units': 'METRIC',
            })
        response.raise_for_status()
        data = response.json()
        route = data['routes'][0]
        distance = number(route['distanceMeters'], 1) / 1000
        duration = seconds(route['duration'])
        baseline = seconds(route['staticDuration']) if 'staticDuration' in route else None
        fallback = bool(data.get('fallbackInfo'))
        delay = max(0, duration - baseline) if baseline is not None and not fallback else None
        warnings = [s for s in route.get('warnings', []) if isinstance(s, str)][:10]
        if fallback:
            warnings.append('Google used fallback routing; traffic delay is unavailable for this leg.')
        result = {
            'origin': origin.label, 'destination': destination.label,
            'distance_km': round(distance, 2), 'duration_minutes': round(duration / 60, 1),
            'static_minutes': round(baseline / 60, 1) if baseline is not None else None,
            'traffic_delay_minutes': round(delay / 60, 1) if delay is not None else None,
            'traffic_delay_ratio': min(10, delay / baseline) if delay is not None and baseline else None,
            'departure_time': departure.isoformat(), 'source': 'Google Maps',
            'travel_mode': 'TWO_WHEELER', 'traffic_status': 'unavailable' if delay is None else 'forecast',
            'road_surface': 'unknown', 'road_classes': 'unknown', 'elevation': None,
            'warnings': warnings,
        }
        if elevation_enabled:
            shape = route.get('polyline', {}).get('encodedPolyline')
            if shape:
                result['elevation'] = await elevation(client, shape, key)
            if result['elevation'] is None:
                result['warnings'].append('Elevation is unavailable; terrain has not been inferred.')
        return result
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        raise MapsUnavailable('A motorcycle route could not be analyzed. Check the locations and Maps connection; no substitute route was invented.') from exc


async def elevation(client, shape: str, key: str) -> dict | None:
    # A small, fixed sample is a terrain overview, not slope or road-surface verification.
    if not isinstance(shape, str) or len(shape) > 10000:
        return None
    try:
        response = await client.get('https://maps.googleapis.com/maps/api/elevation/json', params={
            'path': 'enc:' + shape, 'samples': 32, 'key': key,
        })
        response.raise_for_status()
        data = response.json()
        if data.get('status') != 'OK':
            return None
        heights = [number(p['elevation'], -500) for p in data['results']]
        if len(heights) != 32:
            return None
        return {'sample_count': len(heights), 'min_metres': round(min(heights)),
                'max_metres': round(max(heights)), 'relief_metres': round(max(heights) - min(heights)),
                'source': 'Google Maps',
                'notice': 'Sampled elevation range; not road gradient, surface quality or off-road evidence.'}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        return None
