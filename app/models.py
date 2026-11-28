"""Domain objects. Plain dataclasses that serialise to JSON and back.

The same dict shape is used for the API responses and for the JSONB payload
in Postgres, so a snapshot written today can be read back unchanged later.
New fields get a default, so snapshots stored by an older version (without
that field) still load.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

UNKNOWN_CONDITION = "Unbekannt"


@dataclass(frozen=True)
class CurrentWeather:
    observed_at: str
    temperature_c: float | None
    apparent_temperature_c: float | None
    humidity_pct: float | None
    precipitation_mm: float | None
    wind_speed_kmh: float | None
    weather_code: int | None
    # Human-readable condition in German, as delivered by the weather API.
    condition: str | None = None

    @property
    def description(self) -> str:
        return self.condition or UNKNOWN_CONDITION

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "description": self.description}


@dataclass(frozen=True)
class DailyForecast:
    date: str
    temperature_min_c: float | None
    temperature_max_c: float | None
    precipitation_sum_mm: float | None
    precipitation_probability_pct: float | None
    weather_code: int | None
    condition: str | None = None

    @property
    def description(self) -> str:
        return self.condition or UNKNOWN_CONDITION

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "description": self.description}


@dataclass(frozen=True)
class WeatherReport:
    current: CurrentWeather
    daily: list[DailyForecast] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "current": asdict(self.current),
            "daily": [asdict(day) for day in self.daily],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WeatherReport:
        return cls(
            current=CurrentWeather(**data["current"]),
            daily=[DailyForecast(**day) for day in data.get("daily", [])],
        )


@dataclass(frozen=True)
class Snapshot:
    """One successful upstream fetch for one city. Doubles as cache entry."""

    city: str
    fetched_at: datetime  # timezone-aware, UTC
    report: WeatherReport
    id: int | None = None

    def age_seconds(self, now: datetime) -> float:
        return (now - self.fetched_at).total_seconds()
