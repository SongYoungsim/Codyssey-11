async function checkServerStatus() {
  const statusEl = document.getElementById("api-status");
  if (!statusEl) return;

  try {
    const response = await fetch("/api/ping");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const data = await response.json();
    if (data.status === "ok") {
      statusEl.textContent = "서버 연결 정상 (API 준비 완료)";
    } else {
      statusEl.textContent = "서버 응답을 확인해 주세요.";
    }
  } catch (error) {
    statusEl.textContent = "서버에 연결하지 못했습니다.";
  }
}

checkServerStatus();
