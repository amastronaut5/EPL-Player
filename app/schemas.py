from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    age: int = Field(ge=15, le=50)
    page_views: float = Field(ge=0, le=100_000)
    fpl_value: float = Field(ge=0, le=30)
    fpl_sel: float = Field(ge=0, le=100, description="FPL ownership on a 0–100 scale")
    fpl_points: int = Field(ge=0, le=500)
    role: Literal["Forward", "Midfielder", "Defender", "Goalkeeper"]
    club_tier: Literal["Other club", "Big Six"]
    arrival: Literal["Existing squad", "Domestic signing", "Foreign signing"]


class EstimateRequest(Profile):
    player_id: int | None = Field(default=None, ge=1, description="Exclude this player from peers")


class Peer(BaseModel):
    id: int
    name: str
    club: str
    position: str
    role: str
    market_value: float


class Contribution(BaseModel):
    feature: str
    label: str
    amount: float


class Estimate(BaseModel):
    estimate: float
    lower: float
    upper: float
    target_coverage: float
    model: str
    version: str
    baseline: float
    contributions: list[Contribution]
    peers: list[Peer]
    outside_training_range: list[str]
