# 룰루랄라 여행가자 (Lululala)

지역과 장소 종류, 추천 이유 말투를 선택하면 어울리는 장소·사진·한 줄 추천 이유를 붕붕 찾아 주는 여행 추천 웹 서비스입니다.

- **배포 주소**: https://codyssey-11.vercel.app
- **LLM 모델**: `gemini-3.5-flash-lite` (Google Gemini API, Structured Output JSON 모드)
- **장소·이미지 데이터**: 카카오 로컬 API, 카카오 이미지 검색 API

## 사용 방법

1. 배포 주소(https://codyssey-11.vercel.app)에 접속합니다.
2. **지역**(예: `부산 해운대`, `서울 성수`, `강릉` 등 빠른 선택 칩 또는 직접 입력)과 **장소 종류**(`관광명소`, `맛집`, `카페`, `문화시설`, `숙소`)를 선택합니다.
3. **추천 이유 말투** 2가지 중 하나를 고릅니다.
   - `친한 친구 반말` (기본 선택)
   - `차분한 큐레이터 존댓말`
4. **찾기** 버튼을 누르면 최대 8곳의 추천 장소와 사진, 주소, 한 줄 추천 이유, 카카오맵 링크가 표시됩니다.

## 환경변수

배포 환경(Vercel `Settings → Environment Variables`) 및 로컬 `.env` 파일에 아래 이름으로 등록합니다. *(실제 키 값은 저장소에 올리지 않습니다.)*

- `KAKAO_REST_API_KEY`: 카카오 개발자센터 REST API 키 (로컬 검색·이미지 검색 공용, 카카오맵 API 활성화 필요)
- `GEMINI_API_KEY`: Google AI Studio Gemini API 키
- `OPENWEATHER_API_KEY` *(보너스 1)*: OpenWeatherMap 현재 날씨 API 키 (없어도 장소 추천은 정상 동작)
- `GEMINI_MODEL` *(선택)*: 기본값은 `gemini-3.5-flash-lite`

## 주요 기능 및 예외 처리

- 장소 데이터 API와 LLM API는 모두 **서버 코드(`core/places.py`, `core/reasons.py`)에서만** 호출합니다.
- 로딩 중, 결과 0건, 장소 데이터 API 호출 실패(502 등)를 서로 구분해 안내합니다.
- LLM 호출이 실패해도 장소 목록은 화면에 그대로 남기고 추천 이유 안내 문구만 표시합니다.
- 이미지 검색 실패 또는 원본 이미지 로드 실패 시 `원본 이미지 → 썸네일 → 기본 그래픽 카드` 순서로 대체합니다.
- 장소 수 상한(`MAX_PLACES = 8`)을 적용해 화면과 LLM에 동일한 목록을 사용합니다.

## 프로젝트 구조

```text
.
├── app.py                # FastAPI 서버 및 /api/ping, /api/meta, /api/recommend
├── core/
│   ├── places.py         # 카카오 로컬·이미지 검색 API 호출
│   └── reasons.py        # Gemini API 호출 및 JSON 응답 처리
├── prompts/
│   └── reason.txt        # 추천 이유 생성 프롬프트 템플릿
├── frontend/
│   ├── index.html        # 화면 구조
│   ├── style.css         # 스타일
│   └── script.js         # 조건 입력, API 호출, 상태별 안내 및 카드 렌더링
├── requirements.txt      # Python 의존성 목록
├── .env.example          # 환경변수 이름 템플릿 (값 없음)
├── 기획서.md              # 서비스 기획서
├── README.md             # 서비스 소개 및 사용 안내
└── 제작검증기록.md         # 제작 과정 및 검증 기록
```

## 로컬 실행 방법

```bash
uv venv .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
# .env.example을 .env로 복사한 뒤 KAKAO_REST_API_KEY, GEMINI_API_KEY 입력
.venv/Scripts/python.exe -m uvicorn app:app --reload
```
