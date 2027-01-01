import json
import os
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent
PROMPT_PATH = BASE_DIR / "prompts" / "reason.txt"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

TONE_INSTRUCTIONS: dict[str, str] = {
    "friendly": "친한 친구에게 카톡 보내듯 편안하고 발랄한 반말(~해, ~야, ~추천해!)",
    "curator": "전시나 여행지를 정중하고 담백하게 소개하는 차분한 큐레이터 존댓말(~입니다, ~좋습니다, ~추천합니다.)",
}


class PlaceReason(BaseModel):
    id: str
    reason: str


class ReasonResponse(BaseModel):
    reasons: list[PlaceReason]


class ReasonAPIError(Exception):
    """LLM 추천 이유 생성 실패를 나타내는 예외."""


def _load_prompt_template() -> str:
    if not PROMPT_PATH.exists():
        raise ReasonAPIError(f"프롬프트 파일을 찾을 수 없습니다: {PROMPT_PATH.name}")
    return PROMPT_PATH.read_text(encoding="utf-8")


def _format_places(places: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for place in places:
        lines.append(
            f"- id: {place['id']} | 이름: {place['name']} | "
            f"분류: {place.get('category_name', '')} | 주소: {place.get('address', '')}"
        )
    return "\n".join(lines)


def get_model_name() -> str:
    return os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL


async def generate_reasons(
    places: list[dict[str, Any]],
    tone_id: str,
    weather_summary: str | None = None,
) -> dict[str, str]:
    """장소 목록 전체를 Gemini API에 한 번에 전달해 장소 id별 추천 이유를 반환한다."""
    if not places:
        return {}

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ReasonAPIError("GEMINI_API_KEY 환경변수가 설정되지 않았습니다.")

    template = _load_prompt_template()
    tone_instruction = TONE_INSTRUCTIONS.get(tone_id, TONE_INSTRUCTIONS["friendly"])
    prompt = template.format(
        tone=tone_instruction,
        weather=weather_summary or "정보 없음",
        places=_format_places(places),
    )

    model_name = get_model_name()

    try:
        client = genai.Client(api_key=api_key)
        response = await client.aio.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ReasonResponse,
                temperature=0.7,
            ),
        )
    except Exception as exc:
        raise ReasonAPIError(f"Gemini API 호출에 실패했습니다: {exc}") from exc

    raw_text = (response.text or "").strip()
    if not raw_text:
        raise ReasonAPIError("Gemini API 응답이 비어 있습니다.")

    try:
        parsed = json.loads(raw_text)
        items = parsed.get("reasons") if isinstance(parsed, dict) else None
        if not isinstance(items, list):
            raise ValueError("reasons 필드가 목록 형식이 아닙니다.")
    except (ValueError, TypeError) as exc:
        raise ReasonAPIError(f"Gemini API JSON 응답 해석에 실패했습니다: {exc}") from exc

    allowed_ids = {str(p["id"]) for p in places}
    reason_map: dict[str, str] = {}
    for entry in items:
        if not isinstance(entry, dict):
            continue
        place_id = str(entry.get("id") or "").strip()
        reason_text = str(entry.get("reason") or "").strip()
        if place_id in allowed_ids and reason_text:
            reason_map[place_id] = reason_text

    if not reason_map:
        raise ReasonAPIError("유효한 추천 이유를 응답에서 찾지 못했습니다.")

    return reason_map
