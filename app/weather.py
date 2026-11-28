"""Client for the WeatherAPI.com forecast endpoint.

One request (forecast.json) returns the current conditions and the daily
forecast. Authentication is the API key in the `key` query parameter; the
rate limit is counted per key, not per IP address (see ADR 0005).

Robustness rules for the external dependency:
- without a configured key no request is sent at all,
- every request has a connect and a read timeout,
- transient failures (connection errors, 502/503/504) are retried once
  with exponential backoff,
- anything unexpected becomes a WeatherProviderError, which the service layer
  turns into "serve the last cached value" or a clean 503,
- the API key is never written to logs or exception messages: requests puts
  the full URL (including ?key=...) into its exception texts, so only the
  exception type is logged.
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from app.locations import Location
from app.models import CurrentWeather, DailyForecast, WeatherReport

log = logging.getLogger(__name__)

# The free WeatherAPI.com plan delivers today plus two more days.
FORECAST_DAYS = 3

# HTTP status codes with which WeatherAPI.com rejects the key itself:
# 401 = key missing/invalid, 403 = monthly quota exceeded or key disabled.
KEY_REJECTED = {401, 403}


class WeatherProviderError(RuntimeError):
    """The upstream weather service could not deliver a usable answer."""


class WeatherClient(Protocol):
    def fetch(self, location: Location) -> WeatherReport: ...


def _build_session(retries: int) -> requests.Session:
    retry = Retry(
        total=retries,
        connect=retries,
        read=retries,
        status=retries,
        backoff_factor=0.5,
        status_forcelist=(502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=False,
        raise_on_status=False,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.mount("http://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "weatherwatch (CDS212 student project)"
    return session


class WeatherApiClient:
    def __init__(
        self,
        base_url: str,
        api_key: str | None,
        timeout_seconds: float = 5.0,
        session: requests.Session | None = None,
        retries: int = 1,
    ) -> None:
        self._base_url = base_url
        self._api_key = api_key
        # (connect timeout, read timeout)
        self._timeout = (min(3.0, timeout_seconds), timeout_seconds)
        self._session = session or _build_session(retries)

    def _params(self, location: Location) -> dict[str, Any]:
        return {
            "key": self._api_key,
            "q": f"{location.latitude},{location.longitude}",
            "days": FORECAST_DAYS,
            "lang": "de",
            "aqi": "no",
            "alerts": "no",
        }

    def fetch(self, location: Location) -> WeatherReport:
        if not self._api_key:
            log.error("WEATHER_API_KEY is not set, cannot query the weather API")
            raise WeatherProviderError("WEATHER_API_KEY not configured")

        try:
            response = self._session.get(
                self._base_url, params=self._params(location), timeout=self._timeout
            )
        except requests.RequestException as exc:
            # Only the exception type: the message contains the URL with the key.
            log.warning("upstream request failed for %s: %s", location.slug, type(exc).__name__)
            raise WeatherProviderError(f"upstream unreachable ({type(exc).__name__})") from None

        if response.status_code in KEY_REJECTED:
            log.error(
                "upstream rejected the API key (HTTP %s): key invalid, disabled "
                "or monthly quota exceeded",
                response.status_code,
            )
            raise WeatherProviderError(f"API key rejected (HTTP {response.status_code})")
        if response.status_code != 200:
            log.warning("upstream returned HTTP %s for %s", response.status_code, location.slug)
            raise WeatherProviderError(f"upstream returned HTTP {response.status_code}")

        try:
            return parse_report(response.json())
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            log.warning("upstream payload invalid for %s: %s", location.slug, exc)
            raise WeatherProviderError("upstream payload invalid") from None


def _num(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(f"expected a number, got {type(value).__name__}")
    return float(value)


def _code(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(f"expected a condition code, got {type(value).__name__}")
    return int(value)


def _condition(block: dict[str, Any]) -> tuple[int | None, str | None]:
    condition = block.get("condition") or {}
    if not isinstance(condition, dict):
        raise TypeError("condition must be an object")
    text = condition.get("text")
    if text is not None and not isinstance(text, str):
        raise TypeError("condition.text must be a string")
    return _code(condition.get("code")), (text.strip() if text else None)


def parse_report(payload: Any) -> WeatherReport:
    """Turn the raw WeatherAPI.com JSON into domain objects, validating the shape."""
    if not isinstance(payload, dict):
        raise TypeError("payload must be an object")
    current = payload["current"]
    days = payload["forecast"]["forecastday"]
    if not isinstance(current, dict):
        raise TypeError("current must be an object")
    if not isinstance(days, list):
        raise TypeError("forecast.forecastday must be a list")

    code, text = _condition(current)
    report_current = CurrentWeather(
        observed_at=str(current["last_updated"]),
        temperature_c=_num(current.get("temp_c")),
        apparent_temperature_c=_num(current.get("feelslike_c")),
        humidity_pct=_num(current.get("humidity")),
        precipitation_mm=_num(current.get("precip_mm")),
        wind_speed_kmh=_num(current.get("wind_kph")),
        weather_code=code,
        condition=text,
    )

    daily = []
    for entry in days:
        day = entry["day"]
        if not isinstance(day, dict):
            raise TypeError("forecastday.day must be an object")
        day_code, day_text = _condition(day)
        daily.append(
            DailyForecast(
                date=str(entry["date"]),
                temperature_min_c=_num(day.get("mintemp_c")),
                temperature_max_c=_num(day.get("maxtemp_c")),
                precipitation_sum_mm=_num(day.get("totalprecip_mm")),
                precipitation_probability_pct=_num(day.get("daily_chance_of_rain")),
                weather_code=day_code,
                condition=day_text,
            )
        )
    return WeatherReport(current=report_current, daily=daily)
