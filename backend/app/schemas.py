import re
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .matching import MIN_OVERLAP_MIN
from .places import PLACES

MAX_WINDOW_HOURS = 8
MAX_DAYS_AHEAD = 90


class WindowIn(BaseModel):
    earliest: datetime
    latest: datetime

    @model_validator(mode="after")
    def check_window(self):
        if self.earliest.tzinfo is None or self.latest.tzinfo is None:
            raise ValueError("Times must include a timezone")
        now = datetime.now(timezone.utc)
        length = self.latest - self.earliest
        if length < timedelta(minutes=MIN_OVERLAP_MIN):
            raise ValueError(f"Give a window of at least {MIN_OVERLAP_MIN} minutes")
        if length > timedelta(hours=MAX_WINDOW_HOURS):
            raise ValueError(f"Keep the window under {MAX_WINDOW_HOURS} hours")
        if self.latest <= now:
            raise ValueError("That time has already passed")
        if self.earliest > now + timedelta(days=MAX_DAYS_AHEAD):
            raise ValueError(f"Trips can be posted up to {MAX_DAYS_AHEAD} days ahead")
        return self


class TripIn(WindowIn):
    place_id: str
    direction: Literal["from_campus", "to_campus"]
    seats: int = Field(default=1, ge=1, le=3)
    note: str | None = Field(default=None, max_length=200)

    @field_validator("place_id")
    @classmethod
    def known_place(cls, v: str) -> str:
        if v not in PLACES:
            raise ValueError("Unknown place")
        return v


class JoinIn(WindowIn):
    seats: int = Field(default=1, ge=1, le=3)


class ProfileIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str

    @field_validator("phone")
    @classmethod
    def indian_mobile(cls, v: str) -> str:
        digits = re.sub(r"\D", "", v)
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if not re.fullmatch(r"[6-9]\d{9}", digits):
            raise ValueError("Enter a 10-digit Indian mobile number")
        return "91" + digits


class GoogleLoginIn(BaseModel):
    credential: str
    anon_id: str | None = Field(default=None, max_length=64)


class DevLoginIn(BaseModel):
    email: str
    name: str = "Dev User"
    anon_id: str | None = Field(default=None, max_length=64)


class EventIn(BaseModel):
    name: Literal["landing_view", "signin_click", "post_start", "pool_view", "whatsapp_click", "board_view"]
    anon_id: str | None = Field(default=None, max_length=64)
    props: dict = Field(default_factory=dict)


class ExposeIn(BaseModel):
    experiment: str
    anon_id: str = Field(min_length=8, max_length=64)


class ConfirmIn(BaseModel):
    happened: bool
