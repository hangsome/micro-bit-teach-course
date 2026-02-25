const DEFAULT_DEVICE_ID = document.body.dataset.deviceId || "soil-001";
const POLL_INTERVAL_MS = 5000;

const statusBadge = document.getElementById("status-badge");
const tempValue = document.getElementById("temp-value");
const moisturePct = document.getElementById("moisture-pct");
const moistureRaw = document.getElementById("moisture-raw");
const updatedAt = document.getElementById("updated-at");
const alertState = document.getElementById("alert-state");
const alertList = document.getElementById("alert-list");
const historyBody = document.getElementById("history-body");
const thresholdForm = document.getElementById("threshold-form");
const tempMinInput = document.getElementById("temp-min");
const tempMaxInput = document.getElementById("temp-max");
const moistureMinInput = document.getElementById("moisture-min");
const moistureMaxInput = document.getElementById("moisture-max");
const formMessage = document.getElementById("form-message");

let timerId = null;

function setStatus(type, message) {
  statusBadge.classList.remove("idle", "ok", "err");
  statusBadge.classList.add(type);
  statusBadge.textContent = message;
}

function setAlert(alert) {
  const hasAlert = Boolean(alert && alert.is_alert);
  alertState.classList.toggle("warning", hasAlert);
  alertState.classList.toggle("normal", !hasAlert);
  alertState.textContent = hasAlert ? "告警中" : "正常";

  alertList.innerHTML = "";
  const reasons = hasAlert ? alert.reasons : ["暂无告警"];
  reasons.forEach((reason) => {
    const li = document.createElement("li");
    li.textContent = reason;
    alertList.appendChild(li);
  });
}

function renderThresholds(thresholds) {
  if (!thresholds) {
    return;
  }
  tempMinInput.value = thresholds.temp_min;
  tempMaxInput.value = thresholds.temp_max;
  moistureMinInput.value = thresholds.moisture_min;
  moistureMaxInput.value = thresholds.moisture_max;
}

function renderLatest(payload) {
  if (!payload.latest) {
    tempValue.textContent = "--";
    moisturePct.textContent = "--";
    moistureRaw.textContent = "--";
    updatedAt.textContent = "--";
    setAlert({ is_alert: false, reasons: [] });
    return;
  }

  tempValue.textContent = payload.latest.temp_c;
  moisturePct.textContent = payload.latest.moisture_pct;
  moistureRaw.textContent = payload.latest.moisture_raw;
  updatedAt.textContent = payload.latest.sampled_at;
  setAlert(payload.alert);
}

function renderHistory(items) {
  historyBody.innerHTML = "";
  if (!items || items.length === 0) {
    historyBody.innerHTML = '<tr><td colspan="5" class="empty">暂无数据</td></tr>';
    return;
  }

  items.forEach((item) => {
    const tr = document.createElement("tr");
    const hasAlert = item.alert && item.alert.is_alert;
    tr.innerHTML = `
      <td>${item.sampled_at}</td>
      <td>${item.temp_c}</td>
      <td>${item.moisture_pct}</td>
      <td>${item.moisture_raw}</td>
      <td>${hasAlert ? "是" : "否"}</td>
    `;
    historyBody.appendChild(tr);
  });
}

async function requestJSON(url, options = {}) {
  const resp = await fetch(url, options);
  const body = await resp.json().catch(() => ({}));
  if (!resp.ok || body.ok === false) {
    const message = body.error || `HTTP ${resp.status}`;
    throw new Error(message);
  }
  return body;
}

async function refreshData() {
  try {
    const [latest, history, threshold] = await Promise.all([
      requestJSON(`/api/latest?device_id=${encodeURIComponent(DEFAULT_DEVICE_ID)}`),
      requestJSON(`/api/history?device_id=${encodeURIComponent(DEFAULT_DEVICE_ID)}&limit=100`),
      requestJSON(`/api/thresholds?device_id=${encodeURIComponent(DEFAULT_DEVICE_ID)}`),
    ]);

    renderLatest(latest);
    renderHistory(history.items);
    renderThresholds(threshold.thresholds);
    setStatus("ok", `在线，${new Date().toLocaleTimeString()}`);
  } catch (error) {
    setStatus("err", `更新失败：${error.message}`);
  }
}

function startPolling() {
  if (timerId) {
    clearInterval(timerId);
  }
  timerId = setInterval(() => {
    if (!document.hidden) {
      refreshData();
    }
  }, POLL_INTERVAL_MS);
}

thresholdForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  formMessage.textContent = "保存中...";

  const payload = {
    device_id: DEFAULT_DEVICE_ID,
    temp_min: Number(tempMinInput.value),
    temp_max: Number(tempMaxInput.value),
    moisture_min: Number(moistureMinInput.value),
    moisture_max: Number(moistureMaxInput.value),
  };

  try {
    const result = await requestJSON("/api/thresholds", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    renderThresholds(result.thresholds);
    formMessage.textContent = "阈值已更新";
    await refreshData();
  } catch (error) {
    formMessage.textContent = `保存失败：${error.message}`;
  }
});

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    refreshData();
  }
});

refreshData();
startPolling();
