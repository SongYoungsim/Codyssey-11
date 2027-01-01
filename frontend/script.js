const searchForm = document.getElementById("search-form");
const regionInput = document.getElementById("region-input");
const categorySelect = document.getElementById("category-select");
const searchBtn = document.getElementById("search-btn");
const statusArea = document.getElementById("status-area");
const weatherBanner = document.getElementById("weather-banner");
const resultsArea = document.getElementById("results-area");
const apiStatusEl = document.getElementById("api-status");

function setStatus(type, message) {
  if (!statusArea) return;
  statusArea.className = `status-area ${type}`;
  statusArea.textContent = message;
}

function clearStatus() {
  if (!statusArea) return;
  statusArea.className = "status-area hidden";
  statusArea.textContent = "";
}

function setWeatherBanner(region, weather) {
  if (!weatherBanner) return;
  if (!weather || !weather.summary) {
    weatherBanner.className = "weather-banner hidden";
    weatherBanner.textContent = "";
    return;
  }
  const emoji = weather.emoji || "🌤️";
  weatherBanner.className = "weather-banner";
  weatherBanner.textContent = `${emoji} ${region} 지금 날씨: ${weather.summary}`;
}

function getSelectedTone() {
  const checked = document.querySelector('input[name="tone"]:checked');
  return checked ? checked.value : "friendly";
}

function getCategoryEmoji(category) {
  if (category.includes("맛집") || category.includes("음식")) return "🍽️";
  if (category.includes("카페")) return "☕";
  if (category.includes("숙소") || category.includes("호텔")) return "🏨";
  if (category.includes("문화")) return "🎨";
  return "🗺️";
}

function createFallbackThumb(category) {
  const box = document.createElement("div");
  box.className = "place-thumb-fallback";

  const emoji = document.createElement("span");
  emoji.className = "emoji";
  emoji.textContent = getCategoryEmoji(category);

  const label = document.createElement("span");
  label.textContent = "이미지 준비 중";

  box.append(emoji, label);
  return box;
}

function renderPlaces(items, hasReasonNotice) {
  resultsArea.innerHTML = "";

  items.forEach((item, index) => {
    const card = document.createElement("article");
    card.className = "place-card";
    card.style.animationDelay = `${index * 0.06}s`;

    const thumbWrap = document.createElement("div");
    thumbWrap.className = "place-thumb-wrap";
    if (item.image_url) {
      const img = document.createElement("img");
      img.className = "place-thumb";
      img.src = item.image_url;
      img.alt = `${item.name} 사진`;
      img.loading = "lazy";
      img.referrerPolicy = "no-referrer";
      let triedFallbackThumb = false;
      img.addEventListener("error", () => {
        if (!triedFallbackThumb && item.thumbnail_url && img.src !== item.thumbnail_url) {
          triedFallbackThumb = true;
          img.src = item.thumbnail_url;
          return;
        }
        thumbWrap.innerHTML = "";
        thumbWrap.appendChild(createFallbackThumb(item.category_name || ""));
      });
      thumbWrap.appendChild(img);
    } else {
      thumbWrap.appendChild(createFallbackThumb(item.category_name || ""));
    }

    const body = document.createElement("div");
    body.className = "place-body";

    const meta = document.createElement("div");
    meta.className = "place-meta";
    const tag = document.createElement("span");
    tag.className = "category-tag";
    const categoryLabel = item.category_name || "추천 장소";
    tag.textContent = `${getCategoryEmoji(categoryLabel)} ${categoryLabel}`;
    meta.appendChild(tag);

    const title = document.createElement("h2");
    title.className = "place-title";
    title.textContent = item.name;

    const address = document.createElement("p");
    address.className = "place-address";
    address.textContent = item.address;

    const reason = document.createElement("p");
    if (item.reason) {
      reason.className = "place-reason";
      reason.textContent = item.reason;
    } else {
      reason.className = "place-reason missing";
      reason.textContent = "추천 이유를 불러오지 못했습니다.";
    }

    body.append(meta, title, address, reason);

    if (item.place_url && /^https?:\/\//i.test(item.place_url)) {
      const link = document.createElement("a");
      link.className = "place-link";
      link.href = item.place_url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "🗺️ 카카오맵에서 보기 →";
      body.appendChild(link);
    }

    card.append(thumbWrap, body);
    resultsArea.appendChild(card);
  });
}

async function handleSearch(event) {
  event.preventDefault();
  const region = regionInput.value.trim();
  const category = categorySelect.value.trim();
  const tone = getSelectedTone();

  if (!region || !category) {
    setStatus("error", "지역과 장소 종류를 모두 입력해 주세요.");
    return;
  }

  searchBtn.disabled = true;
  resultsArea.innerHTML = "";
  setWeatherBanner("", null);
  setStatus("loading", `🚗 ${region}의 ${category} 보물 장소를 붕붕 찾고 있어요...`);

  try {
    const params = new URLSearchParams({ region, category, tone });
    const response = await fetch(`/api/recommend?${params.toString()}`);
    const data = await response.json();

    if (!response.ok || data.error) {
      setStatus(
        "error",
        data.error || "장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
      );
      return;
    }

    const items = Array.isArray(data.items) ? data.items : [];
    if (items.length === 0) {
      setStatus(
        "empty",
        `🥺 '${region} · ${category}' 조건에 맞는 장소가 없어요. 다른 지역이나 종류를 골라 볼까요?`,
      );
      return;
    }

    if (data.notice) {
      setStatus("notice", `⚠️ ${data.notice}`);
    } else {
      clearStatus();
    }

    setWeatherBanner(region, data.weather);
    renderPlaces(items, Boolean(data.notice));
  } catch (error) {
    setStatus("error", "😥 장소 정보를 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요!");
  } finally {
    searchBtn.disabled = false;
  }
}

async function checkServerStatus() {
  if (!apiStatusEl) return;
  try {
    const response = await fetch("/api/ping");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    apiStatusEl.textContent = data.status === "ok"
      ? "✅ 서버 연결 정상 (여행 준비 완료!)"
      : "서버 응답을 확인해 주세요.";
  } catch (error) {
    apiStatusEl.textContent = "서버에 연결하지 못했습니다.";
  }
}

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    const value = chip.getAttribute("data-region");
    if (value) {
      regionInput.value = value;
      regionInput.focus();
    }
  });
});

if (searchForm) {
  searchForm.addEventListener("submit", handleSearch);
}

checkServerStatus();
