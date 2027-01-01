import asyncio
import os
from typing import Any

import httpx

KAKAO_LOCAL_SEARCH_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
KAKAO_IMAGE_SEARCH_URL = "https://dapi.kakao.com/v2/search/image"
MAX_PLACES = 8

CATEGORY_MAP: dict[str, dict[str, str]] = {
    "관광명소": {"code": "AT4", "keyword": "관광명소"},
    "맛집": {"code": "FD6", "keyword": "맛집"},
    "카페": {"code": "CE7", "keyword": "카페"},
    "문화시설": {"code": "CT1", "keyword": "문화시설"},
    "숙소": {"code": "AD5", "keyword": "숙소"},
}


class PlaceAPIError(Exception):
    """장소 데이터 API 호출 실패 또는 오류 응답을 나타내는 예외."""


def _get_kakao_api_key() -> str:
    api_key = os.getenv("KAKAO_REST_API_KEY", "").strip()
    if not api_key:
        raise PlaceAPIError("KAKAO_REST_API_KEY 환경변수가 설정되지 않았습니다.")
    return api_key


async def _fetch_images(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    region: str,
    place_name: str,
) -> tuple[str | None, str | None]:
    """카카오 이미지 검색 API로 원본 이미지와 썸네일 URL을 함께 조회한다. 실패 시 (None, None)."""
    query = f"{region} {place_name}".strip()
    params = {"query": query, "size": 1, "sort": "accuracy"}
    try:
        response = await client.get(
            KAKAO_IMAGE_SEARCH_URL,
            headers=headers,
            params=params,
            timeout=5.0,
        )
        if response.status_code != 200:
            return None, None
        payload = response.json()
        documents = payload.get("documents")
        if not isinstance(documents, list) or not documents:
            return None, None
        doc = documents[0]
        image_url = doc.get("image_url")
        thumb_url = doc.get("thumbnail_url")
        return (
            str(image_url) if image_url else None,
            str(thumb_url) if thumb_url else None,
        )
    except (httpx.HTTPError, ValueError):
        return None, None


async def search_places(region: str, category: str) -> list[dict[str, Any]]:
    """카카오 로컬 API로 장소를 검색하고, 각 장소의 썸네일 URL을 함께 붙여 반환한다."""
    clean_region = region.strip()
    clean_category = category.strip()

    if not clean_region or not clean_category:
        raise PlaceAPIError("지역과 장소 종류를 모두 입력해 주세요.")

    api_key = _get_kakao_api_key()
    headers = {"Authorization": f"KakaoAK {api_key}"}

    category_info = CATEGORY_MAP.get(clean_category)
    keyword = category_info["keyword"] if category_info else clean_category
    params: dict[str, Any] = {
        "query": f"{clean_region} {keyword}",
        "size": MAX_PLACES,
        "sort": "accuracy",
    }
    if category_info and category_info.get("code"):
        params["category_group_code"] = category_info["code"]

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                KAKAO_LOCAL_SEARCH_URL,
                headers=headers,
                params=params,
                timeout=8.0,
            )

            if response.status_code != 200:
                detail = ""
                try:
                    err_body = response.json()
                    if isinstance(err_body, dict):
                        detail = str(err_body.get("message") or err_body.get("errorType") or "")
                except ValueError:
                    detail = ""
                raise PlaceAPIError(
                    f"장소 API 오류 (HTTP {response.status_code})"
                    + (f": {detail}" if detail else "")
                )

            payload = response.json()
            if not isinstance(payload, dict):
                raise PlaceAPIError("장소 API 응답 형식이 올바르지 않습니다.")
            if payload.get("errorType") or payload.get("errorMessage"):
                raise PlaceAPIError(
                    str(payload.get("message") or payload.get("errorMessage") or "장소 API 오류")
                )

            documents = payload.get("documents")
            if not isinstance(documents, list):
                raise PlaceAPIError("장소 목록 데이터를 찾지 못했습니다.")

            # LLM과 화면에 동일한 목록을 사용하기 위해 상한(MAX_PLACES)까지 자른다.
            limited_docs = documents[:MAX_PLACES]
            if not limited_docs:
                return []

            # 이미지 검색은 보조 정보이므로 실패해도 장소 목록 자체는 유지한다.
            image_tasks = [
                _fetch_images(
                    client,
                    headers,
                    clean_region,
                    str(doc.get("place_name", "")),
                )
                for doc in limited_docs
            ]
            images = await asyncio.gather(*image_tasks)

            places: list[dict[str, Any]] = []
            for idx, doc in enumerate(limited_docs):
                name = str(doc.get("place_name") or "").strip()
                if not name:
                    continue
                address = str(doc.get("road_address_name") or doc.get("address_name") or "").strip()
                image_url, thumbnail_url = images[idx]
                try:
                    lat = float(doc["y"]) if doc.get("y") not in (None, "") else None
                    lon = float(doc["x"]) if doc.get("x") not in (None, "") else None
                except (ValueError, TypeError):
                    lat, lon = None, None
                places.append(
                    {
                        "id": str(doc.get("id") or f"place-{idx}"),
                        "name": name,
                        "address": address or "주소 정보 없음",
                        "category_name": str(doc.get("category_name") or clean_category).split(" > ")[-1],
                        "place_url": str(doc.get("place_url") or ""),
                        "image_url": image_url or thumbnail_url,
                        "thumbnail_url": thumbnail_url,
                        "lat": lat,
                        "lon": lon,
                        "reason": None,
                    }
                )
            return places
    except PlaceAPIError:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        raise PlaceAPIError(f"장소 API 통신에 실패했습니다: {exc}") from exc
