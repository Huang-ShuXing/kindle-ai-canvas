"""Free real-time weather fetcher using Open-Meteo (no API key or extra packages required)."""

from dataclasses import dataclass
import json
from typing import Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen


WMO_WEATHER_ZH = {
    0: "晴朗",
    1: "大部晴朗",
    2: "多云",
    3: "阴天",
    45: "有雾",
    48: "雾凇",
    51: "毛毛雨",
    53: "小雨",
    55: "细雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    71: "小雪",
    73: "中雪",
    75: "大雪",
    80: "阵雨",
    81: "中阵雨",
    82: "强阵雨",
    95: "雷阵雨",
    96: "雷雨伴冰雹",
}


@dataclass
class WeatherInfo:
    city: str
    temp_c: float
    min_c: float
    max_c: float
    condition: str
    humidity: int
    wind_kmh: float


def _http_get_json(url: str, params: dict, timeout: int = 10) -> dict:
    full_url = f"{url}?{urlencode(params)}"
    req = Request(full_url, headers={"User-Agent": "KindleAICanvas/1.0"})
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _geocode_city(city: str) -> Optional[tuple[float, float, str]]:
    try:
        data = _http_get_json(
            "https://geocoding-api.open-meteo.com/v1/search",
            {"name": city, "count": 1, "language": "zh", "format": "json"},
        )
        results = data.get("results") or []
        if results:
            r = results[0]
            return float(r["latitude"]), float(r["longitude"]), r.get("name", city)
    except Exception:
        pass
    return None


def fetch_weather(city: str = "上海") -> WeatherInfo:
    """Fetch live weather for a city; falls back gracefully when offline."""
    geo = _geocode_city(city)
    if geo:
        lat, lon, resolved_name = geo
        try:
            data = _http_get_json(
                "https://api.open-meteo.com/v1/forecast",
                {
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
                    "daily": "temperature_2m_max,temperature_2m_min",
                    "timezone": "auto",
                    "forecast_days": 1,
                },
            )
            cur = data.get("current", {})
            daily = data.get("daily", {})
            code = int(cur.get("weather_code", 0))
            return WeatherInfo(
                city=resolved_name,
                temp_c=float(cur.get("temperature_2m", 20.0)),
                min_c=float((daily.get("temperature_2m_min") or [15.0])[0]),
                max_c=float((daily.get("temperature_2m_max") or [24.0])[0]),
                condition=WMO_WEATHER_ZH.get(code, "多云"),
                humidity=int(cur.get("relative_humidity_2m", 55)),
                wind_kmh=float(cur.get("wind_speed_10m", 8.0)),
            )
        except Exception:
            pass

    return WeatherInfo(
        city=city,
        temp_c=18.0,
        min_c=12.0,
        max_c=22.0,
        condition="晴朗",
        humidity=50,
        wind_kmh=6.0,
    )
