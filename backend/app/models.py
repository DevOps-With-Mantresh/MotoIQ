from typing import Literal
from pydantic import BaseModel, Field, model_validator

class Rider(BaseModel):
    height_cm: int = Field(ge=140, le=215, default=180)
    weight_kg: int = Field(ge=40, le=180, default=85)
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
    @model_validator(mode='after')
    def mix(self):
        if self.city + self.highway + self.rough != 100:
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
