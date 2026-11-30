from typing import Literal
from pydantic import BaseModel, Field, model_validator

class RouteContext(BaseModel):
    """Derived riding demands, not measured city/highway/rough-road percentages."""
    commute_monthly_km: float = Field(ge=0, le=100000)
    leisure_monthly_km: float = Field(ge=0, le=100000)
    traffic_delay_ratio: float | None = Field(default=None, ge=0, le=10)
    source: Literal['Google Maps'] = 'Google Maps'

class Rider(BaseModel):
    height_cm: int | None = Field(ge=140, le=215, default=180)
    weight_kg: int | None = Field(ge=40, le=180, default=85)
    inseam_cm: int | None = Field(default=None, ge=55, le=110)
    experience: Literal['beginner','intermediate','experienced'] = 'intermediate'
    budget_inr: int = Field(ge=50000, le=3000000, default=350000)
    monthly_budget_inr: int = Field(ge=1000, le=200000, default=15000)
    commute_km: float = Field(ge=0, le=250, default=32)
    commute_days: int = Field(ge=0, le=31, default=22)
    weekend_km: float = Field(ge=0, le=5000, default=400)
    city: int = Field(ge=0, le=100, default=60)
    highway: int = Field(ge=0, le=100, default=30)
    rough: int = Field(ge=0, le=100, default=10)
    style: Literal['any','classic','adventure','roadster','sport'] = 'classic'
    pillion: bool = False
    favourite_id: str | None = Field(default=None, max_length=80)
    down_payment_inr: int = Field(ge=0, le=3000000, default=120000)
    loan_months: int = Field(ge=12, le=84, default=36)
    interest_pct: float = Field(ge=0, le=30, default=10)
    petrol_inr: float = Field(ge=50, le=250, default=105)
    route_context: RouteContext | None = None
    # New onboarding can explicitly omit unsupported terrain assumptions.
    terrain_known: bool = True
    @model_validator(mode='after')
    def mix(self):
        if self.terrain_known and self.city + self.highway + self.rough != 100:
            raise ValueError('City, highway and rough terrain must total 100%')
        return self

class Coordinate(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)

class Ride(BaseModel):
    bike_id: str = Field(max_length=80)
    origin: str = Field(min_length=1, max_length=100)
    destination: str = Field(min_length=1, max_length=100)
    distance_km: float | None = Field(default=None, gt=0, le=10000)
    terrain: Literal['city','highway','rough','mixed','hills'] = 'mixed'
    weather: Literal['dry','rain','heat','unknown'] = 'unknown'
    origin_coord: Coordinate | None = None
    destination_coord: Coordinate | None = None
    @model_validator(mode='after')
    def route_input(self):
        if (self.origin_coord is None) != (self.destination_coord is None):
            raise ValueError('Provide both coordinates or neither')
        if self.distance_km is None and self.origin_coord is None:
            raise ValueError('Provide a planned distance or coordinates')
        return self

class Chat(BaseModel):
    rider: Rider
    question: str = Field(min_length=2, max_length=1500)


class LocationSearch(BaseModel):
    query: str = Field(min_length=3, max_length=200)
    share_locations: bool = False


class SelectedPlace(BaseModel):
    place_id: str = Field(min_length=1, max_length=256, pattern=r'^[A-Za-z0-9_-]+$')
    label: str = Field(min_length=1, max_length=500)


class Discovery(BaseModel):
    rider: Rider
    home: SelectedPlace
    office: SelectedPlace | None = None
    weekend: SelectedPlace | None = None
    office_days_per_week: int = Field(default=5, ge=0, le=7)
    weekend_trips_per_month: int = Field(default=1, ge=0, le=8)
    # Local time at the route origin, interpreted server-side for the initial Indian market.
    commute_departure: str = Field(default='09:00', pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    commute_return: str = Field(default='18:00', pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    share_locations: bool = False

    @model_validator(mode='after')
    def destinations(self):
        if not self.share_locations:
            raise ValueError('Allow Google Maps to process these locations before route analysis')
        if not ((self.office and self.office_days_per_week) or (self.weekend and self.weekend_trips_per_month)):
            raise ValueError('Add an office or weekend destination with a non-zero riding frequency')
        for destination in (self.office, self.weekend):
            if destination and destination.place_id == self.home.place_id:
                raise ValueError('Choose a destination different from your starting area')
        return self
