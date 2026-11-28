import logging

import pytest
import requests
from prometheus_client import CollectorRegistry

from app import create_app
from app.config import Config
from app.locations import LOCATIONS, UnknownLocationError, resolve
from app.models import CurrentWeather, WeatherReport
from app.weather import FORECAST_DAYS, WeatherApiClient, WeatherProviderError, parse_report

# Shape of https://api.weatherapi.com/v1/forecast.json (fields we use).
PAYLOAD = {
    "location": {"name": "Chur", "country": "Switzerland"},
    "current": {
        "last_updated": "2026-11-27 20:15",
        "temp_c": 3.9,
        "feelslike_c": 0.4,
        "humidity": 76,
        "precip_mm": 0.0,
        "wind_kph": 8.3,
        "condition": {"text": "Teilweise bewölkt", "code": 1003},
    },
    "forecast": {
        "forecastday": [
            {
                "date": "2026-11-27",
                "day": {
                    "maxtemp_c": 5.3,
                    "mintemp_c": -2.1,
                    "totalprecip_mm": 0.0,
                    "daily_chance_of_rain": 10,
                    "condition": {"text": "Sonnig", "code": 1000},
                },
            },
            {
                "date": "2026-11-28",
                "day": {
                    "maxtemp_c": 1.2,
                    "mintemp_c": -4.0,
                    "totalprecip_mm": 3.4,
                    "daily_chance_of_rain": 80,
                    "condition": {"text": "Leichter Schneefall", "code": 1213},
                },
            },
        ]
    },
}
KEY = "test-key-not-real"


class FakeResponse:
    def __init__(self, status_code=200, payload=None, json_error=False):
        self.status_code = status_code
        self._payload = payload
        self._json_error = json_error

    def json(self):
        if self._json_error:
            raise ValueError("no json")
        return self._payload


class FakeSession:
    def __init__(self, response=None, exc=None):
        self.response = response
        self.exc = exc
        self.requests = []

    def get(self, url, params=None, timeout=None):
        self.requests.append({"url": url, "params": params, "timeout": timeout})
        if self.exc:
            raise self.exc
        return self.response


def client_with(session, api_key=KEY):
    return WeatherApiClient(
        "https://api.weatherapi.com/v1/forecast.json", api_key=api_key, session=session
    )


# --- parsing -----------------------------------------------------------------


def test_parse_report_maps_fields():
    report = parse_report(PAYLOAD)
    assert report.current.temperature_c == 3.9
    assert report.current.humidity_pct == 76.0
    assert report.current.observed_at == "2026-11-27 20:15"
    assert report.current.description == "Teilweise bewölkt"
    assert report.current.weather_code == 1003
    assert [d.date for d in report.daily] == ["2026-11-27", "2026-11-28"]
    assert report.daily[1].description == "Leichter Schneefall"
    assert report.daily[1].precipitation_probability_pct == 80.0
    assert report.daily[1].temperature_min_c == -4.0


def test_report_round_trips_through_dict():
    report = parse_report(PAYLOAD)
    assert WeatherReport.from_dict(report.to_dict()) == report


def test_snapshot_from_older_version_without_condition_still_loads():
    old = {
        "current": {
            "observed_at": "2026-11-15T15:00",
            "temperature_c": 4.0,
            "apparent_temperature_c": 1.0,
            "humidity_pct": 80.0,
            "precipitation_mm": 0.0,
            "wind_speed_kmh": 10.0,
            "weather_code": 3,
        },
        "daily": [],
    }
    report = WeatherReport.from_dict(old)
    assert report.current.condition is None
    assert report.current.description == "Unbekannt"


def test_missing_optional_values_become_none():
    payload = {
        "current": {"last_updated": "2026-11-27 20:15"},
        "forecast": {"forecastday": [{"date": "2026-11-27", "day": {}}]},
    }
    report = parse_report(payload)
    assert report.current.temperature_c is None
    assert report.current.description == "Unbekannt"
    assert report.daily[0].temperature_max_c is None


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"current": {}},
        {"current": {"last_updated": "x"}, "forecast": {}},
        {"current": {"last_updated": "x"}, "forecast": {"forecastday": "nope"}},
        {"current": "nope", "forecast": {"forecastday": []}},
        {"current": {"last_updated": "x", "temp_c": "warm"}, "forecast": {"forecastday": []}},
        {"current": {"last_updated": "x", "condition": "sunny"}, "forecast": {"forecastday": []}},
        {
            "current": {"last_updated": "x", "condition": {"code": True}},
            "forecast": {"forecastday": []},
        },
        {
            "current": {"last_updated": "x", "condition": {"text": 5}},
            "forecast": {"forecastday": []},
        },
        {"current": {"last_updated": "x"}, "forecast": {"forecastday": [{"date": "d"}]}},
        {
            "current": {"last_updated": "x"},
            "forecast": {"forecastday": [{"date": "d", "day": []}]},
        },
    ],
)
def test_malformed_payload_is_rejected(payload):
    with pytest.raises((TypeError, KeyError, ValueError)):
        parse_report(payload)


def test_unknown_condition_is_described_as_unknown():
    weather = CurrentWeather("t", None, None, None, None, None, None, condition=None)
    assert weather.description == "Unbekannt"


# --- client ------------------------------------------------------------------


def test_client_sends_expected_query():
    session = FakeSession(FakeResponse(payload=PAYLOAD))
    client_with(session).fetch(LOCATIONS["chur"])
    params = session.requests[0]["params"]
    chur = LOCATIONS["chur"]
    assert params["q"] == f"{chur.latitude},{chur.longitude}"
    assert params["key"] == KEY
    assert params["days"] == FORECAST_DAYS == 3
    assert params["lang"] == "de"
    assert params["aqi"] == "no"
    assert session.requests[0]["timeout"] == (3.0, 5.0)


def test_client_without_key_sends_no_request():
    session = FakeSession(FakeResponse(payload=PAYLOAD))
    with pytest.raises(WeatherProviderError, match="not configured"):
        client_with(session, api_key=None).fetch(LOCATIONS["chur"])
    assert session.requests == []


@pytest.mark.parametrize("status", [401, 403])
def test_client_reports_rejected_key(status, caplog):
    session = FakeSession(FakeResponse(status_code=status, payload={"error": {"code": 2006}}))
    with caplog.at_level(logging.DEBUG), pytest.raises(WeatherProviderError, match="key rejected"):
        client_with(session).fetch(LOCATIONS["chur"])
    assert KEY not in caplog.text


def test_client_maps_http_error():
    session = FakeSession(FakeResponse(status_code=503))
    with pytest.raises(WeatherProviderError, match="HTTP 503"):
        client_with(session).fetch(LOCATIONS["chur"])


def test_client_maps_network_error_without_leaking_the_key(caplog):
    leaky = requests.ConnectionError(f"failed for https://x/?key={KEY}")
    session = FakeSession(exc=leaky)
    with caplog.at_level(logging.DEBUG), pytest.raises(WeatherProviderError) as info:
        client_with(session).fetch(LOCATIONS["chur"])
    assert KEY not in str(info.value)
    assert info.value.__cause__ is None
    assert KEY not in caplog.text


def test_client_maps_invalid_json():
    session = FakeSession(FakeResponse(json_error=True))
    with pytest.raises(WeatherProviderError, match="invalid"):
        client_with(session).fetch(LOCATIONS["chur"])


def test_client_builds_retrying_session_by_default():
    client = WeatherApiClient("https://api.weatherapi.com/v1/forecast.json", api_key=KEY)
    adapter = client._session.get_adapter("https://api.weatherapi.com")
    assert adapter.max_retries.total == 1
    assert 503 in adapter.max_retries.status_forcelist
    assert 429 not in adapter.max_retries.status_forcelist
    assert adapter.max_retries.respect_retry_after_header is False


def test_urllib3_debug_logging_is_silenced():
    """urllib3 logs request URLs (with the key) at DEBUG; the app must mute it."""
    config = Config(database_url=None, version="t", commit="c", log_level="DEBUG")
    create_app(config=config, registry=CollectorRegistry())
    assert logging.getLogger("urllib3").getEffectiveLevel() >= logging.WARNING


def test_resolve_location():
    assert resolve(None, "chur").name == "Chur"
    assert resolve(" Davos ", "chur").slug == "davos"
    with pytest.raises(UnknownLocationError):
        resolve("atlantis", "chur")
