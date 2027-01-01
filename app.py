import logging
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from core.places import CATEGORY_MAP, PlaceAPIError, search_places
from core.reasons import ReasonAPIError, generate_reasons, get_model_name
from core.weather import WeatherAPIError, fetch_current_weather

load_dotenv()
logger = logging.getLogger("lululala")

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"

TONE_OPTIONS = {
    "friendly": "친한 친구 반말",
    "curator": "차분한 큐레이터 존댓말",
}

app = FastAPI(title="룰루랄라 여행가자")


@app.get("/api/ping")
def ping():
    return {"status": "ok"}


@app.get("/api/meta")
def get_meta():
    return {
        "categories": list(CATEGORY_MAP.keys()),
        "tones": [
            {"id": tone_id, "label": label}
            for tone_id, label in TONE_OPTIONS.items()
        ],
    }


@app.get("/api/recommend")
async def recommend(
    region: str = Query(..., min_length=1, max_length=50, description="검색 지역"),
    category: str = Query(..., min_length=1, max_length=30, description="장소 종류"),
    tone: str = Query("friendly", description="추천 이유 말투"),
):
    selected_tone = tone if tone in TONE_OPTIONS else "friendly"

    try:
        places = await search_places(region=region, category=category)
    except PlaceAPIError as exc:
        return JSONResponse(
            status_code=502,
            content={
                "items": [],
                "error": "장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
                "detail": str(exc),
            },
        )

    if not places:
        return {
            "items": [],
            "tone": selected_tone,
            "query": {"region": region.strip(), "category": category.strip()},
        }

    weather: dict | None = None
    first_with_coords = next(
        (p for p in places if p.get("lat") is not None and p.get("lon") is not None),
        None,
    )
    if first_with_coords:
        try:
            weather = await fetch_current_weather(
                lat=float(first_with_coords["lat"]),
                lon=float(first_with_coords["lon"]),
            )
        except WeatherAPIError as exc:
            logger.warning("날씨 정보 조회 실패 (region=%s): %s", region.strip(), exc)

    notice: str | None = None
    try:
        reason_map = await generate_reasons(
            places=places,
            tone_id=selected_tone,
            weather_summary=weather["summary"] if weather else None,
        )
        for place in places:
            place["reason"] = reason_map.get(place["id"])
    except ReasonAPIError as exc:
        logger.warning("추천 이유 생성 실패 (model=%s, tone=%s): %s", get_model_name(), selected_tone, exc)
        notice = "추천 이유를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요."

    response_body = {
        "items": places,
        "tone": selected_tone,
        "model": get_model_name(),
        "weather": weather,
        "query": {"region": region.strip(), "category": category.strip()},
    }
    if notice:
        response_body["notice"] = notice
    return response_body


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
