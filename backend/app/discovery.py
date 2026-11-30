"""Translate selected destinations into measured travel demand for the existing engine."""
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from pydantic import ValidationError

from . import maps
from .engine import recommend, scenario
from .models import Discovery, Rider, RouteContext

INDIA = ZoneInfo('Asia/Kolkata')


def next_day_time(now, time_text, weekend=False):
    hour, minute = map(int, time_text.split(':'))
    day = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    while day <= now + timedelta(minutes=5) or (day.weekday() != 5 if weekend else day.weekday() >= 5):
        day += timedelta(days=1)
    return day


async def discover(req: Discovery) -> dict:
    maps.api_key()  # Fail before scheduling any external requests.
    now = datetime.now(INDIA)
    jobs = []
    if req.office and req.office_days_per_week:
        outbound = next_day_time(now, req.commute_departure)
        hour, minute = map(int, req.commute_return.split(':'))
        inbound = outbound.replace(hour=hour, minute=minute)
        if inbound <= outbound:
            inbound += timedelta(days=1)
        jobs.extend([('commute_out', req.home, req.office, outbound),
                     ('commute_back', req.office, req.home, inbound)])
    if req.weekend and req.weekend_trips_per_month:
        outbound = next_day_time(now, '08:00', weekend=True)
        inbound = (outbound + timedelta(days=1)).replace(hour=17)
        jobs.extend([('weekend_out', req.home, req.weekend, outbound),
                     ('weekend_back', req.weekend, req.home, inbound)])
    async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
        # At most four Routes calls; no unbounded retries or silent car-route fallback.
        values = await asyncio.gather(*(maps.compute_route(client, start, end, departure)
                                        for _, start, end, departure in jobs), return_exceptions=True)
    if any(isinstance(value, Exception) for value in values):
        raise maps.MapsUnavailable('Some routes could not be analyzed. Check the locations and Maps connection, then retry. No partial mileage has been used for affordability.')
    routes = {job[0]: value for job, value in zip(jobs, values)}
    commute_km = sum(r['distance_km'] for k, r in routes.items() if k.startswith('commute'))
    leisure_km = sum(r['distance_km'] for k, r in routes.items() if k.startswith('weekend'))
    days = round(req.office_days_per_week * 52 / 12) if req.office else 0
    leisure_monthly = leisure_km * req.weekend_trips_per_month
    traffic_routes = [r for k, r in routes.items() if k.startswith('commute')]
    traffic_ratio = None
    if traffic_routes and all(r['traffic_delay_ratio'] is not None for r in traffic_routes):
        baseline = sum(r['static_minutes'] for r in traffic_routes)
        traffic_ratio = min(10, sum(r['traffic_delay_minutes'] for r in traffic_routes) / baseline) if baseline else None
    context = RouteContext(commute_monthly_km=commute_km * days,
                           leisure_monthly_km=leisure_monthly, traffic_delay_ratio=traffic_ratio)
    data = req.rider.model_dump()
    data.update(commute_km=commute_km, commute_days=days, weekend_km=leisure_monthly,
                terrain_known=False, route_context=context.model_dump())
    try:
        rider = Rider.model_validate(data)
    except ValidationError as exc:
        raise maps.MapsUnavailable('These locations produce distances beyond the current planner limits (250 km daily commute or 5,000 km leisure riding per month). Please check your selected places.') from exc
    assumptions = [
        f'{days} office days per month, based on {req.office_days_per_week if req.office else 0} days per week.',
        f'{req.weekend_trips_per_month if req.weekend else 0} return weekend trips per month.',
        'Commute traffic is forecast for the next weekday at your selected times (India time), not a typical-month traffic measurement.',
        'Weekend routes use the next Saturday at 08:00 outbound and Sunday at 17:00 returning (India time).',
        'Other errands and unscheduled rides are not included in monthly distance.',
        'Road classes, surfaces and potholes are unknown and do not contribute a terrain score.',
        'Google Maps motorcycle routes are in beta and may miss suitable roads; verify restrictions and conditions.',
    ]
    return {'rider': rider.model_dump(), 'recommendation': recommend(rider), 'scenarios': scenario(rider),
            'routes': routes, 'monthly_km': round(context.commute_monthly_km + context.leisure_monthly_km, 1),
            'assumptions': assumptions, 'source': 'Google Maps',
            'analyzed_at': now.isoformat()}
