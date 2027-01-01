import logging
import os
import re
from typing import Any

import httpx

OPENWEATHER_CURRENT_URL = "https://api.openweathermap.org/data/2.5/weather"

# httpx/httpcore INFO 로그에 appid 쿼리 파라미터(API 키)가 그대로 찍히는 것을 방지한다.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


def _redact_api_key(text: str) -> str:
    return re.sub(r"(appid=)[^&\s]+", r"\1***", text)


class WeatherAPIError(Exception):
    """날씨 API 호출 실패 또는 오류 응답을 나타내는 예외."""


def _pick_weather_emoji(weather_main: str) -> str:
    kind = weather_main.lower()
    if "clear" in kind:
        return "☀️"
    if "rain" in kind or "drizzle" in kind:
        return "🌧️"
    if "thunder" in kind:
        return "⛈️"
    if "snow" in kind:
        return "❄️"
    if "cloud" in kind:
        return "⛅"
    if "mist" in kind or "fog" in kind or "haze" in kind:
        return "🌫️"
    return "🌤️"


async def fetch_current_weather(lat: float, lon: float) -> dict[str, Any]:
    """OpenWeatherMap API로 위경도 좌표의 현재 날씨를 조회한다."""
    api_key = os.getenv("OPENWEATHER_API_KEY", "").strip()
    if not api_key:
        raise WeatherAPIError("OPENWEATHER_API_KEY 환경변수가 설정되지 않았습니다.")

    params = {
        "lat": lat,
        "lon": lon,
        "appid": api_key,
        "units": "metric",
        "lang": "kr",
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                OPENWEATHER_CURRENT_URL,
                params=params,
                timeout=6.0,
            )

        if response.status_code != 200:
            detail = ""
            try:
                err = response.json()
                if isinstance(err, dict):
                    detail = str(err.get("message") or "")
            except ValueError:
                detail = ""
            raise WeatherAPIError(
                f"날씨 API 오류 (HTTP {response.status_code})"
                + (f": {detail}" if detail else "")
            )

        payload = response.json()
        weather_list = payload.get("weather") or []
        main_info = payload.get("main") or {}
        if not isinstance(weather_list, list) or not weather_list or not isinstance(main_info, dict):
            raise WeatherAPIError("날씨 API 응답 형식이 올바르지 않습니다.")

        first = weather_list[0]
        description = str(first.get("description") or "").strip() or "날씨 정보"
        weather_main = str(first.get("main") or "")
        temp = round(float(main_info.get("temp", 0.0)), 1)
        feels_like = round(float(main_info.get("feels_like", temp)), 1)
        humidity = int(main_info.get("humidity", 0))
        emoji = _pick_weather_emoji(weather_main)

        summary = f"{description}, {temp}°C (체감 {feels_like}°C, 습도 {humidity}%)"
        return {
            "description": description,
            "temp": temp,
            "feels_like": feels_like,
            "humidity": humidity,
            "emoji": emoji,
            "summary": summary,
        }
    except WeatherAPIError:
        raise
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        raise WeatherAPIError(
            f"날씨 API 통신에 실패했습니다: {_redact_api_key(str(exc))}"
        ) from exc
