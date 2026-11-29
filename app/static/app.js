const $ = (selector) => document.querySelector(selector);

const deviceSelect = $("#device");
const expirationInput = $("#expiration");
const form = $("#create-form");
const errorBox = $("#create-error");
const sharesBody = $("#shares-body");
const emptyBox = $("#empty");

let map = null;
let marker = null;

function pad(value) {
  return String(value).padStart(2, "0");
}

function localDateTime(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function setDefaultExpiration() {
  expirationInput.value = localDateTime(new Date(Date.now() + 60 * 60 * 1000));
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `HTTP ${response.status}`);
  }
  return data;
}

function formatDate(value) {
  if (!value) return "";
  try {
    return new Date(value).toLocaleString();
  } catch {
    return value;
  }
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[char]));
}

function initMap() {
  if (map || typeof L === "undefined") return;
  map = L.map("map").setView([39.5, -8.0], 6);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
}

async function loadPosition(deviceId) {
  if (!deviceId || typeof L === "undefined") return;
  initMap();
  try {
    const positions = await api(`api/positions?device_id=${deviceId}`);
    if (!positions.length) return;
    const latest = positions[positions.length - 1];
    const lat = Number(latest.latitude);
    const lon = Number(latest.longitude);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
    if (!marker) {
      marker = L.marker([lat, lon]).addTo(map);
    } else {
      marker.setLatLng([lat, lon]);
    }
    marker.bindPopup(
      `${latest.deviceTime || latest.fixTime || ""}<br>${lat.toFixed(5)}, ${lon.toFixed(5)}`
    ).openPopup();
    map.setView([lat, lon], 15);
  } catch (error) {
    console.error("position error", error);
  }
}

async function loadDevices() {
  const devices = await api("api/devices");
  deviceSelect.innerHTML = "";
  for (const device of devices) {
    const option = document.createElement("option");
    option.value = device.id;
    option.textContent = `${device.name || device.uniqueId} (${device.status || "?"})`;
    deviceSelect.appendChild(option);
  }
  if (devices.length) {
    await loadPosition(deviceSelect.value);
  }
}

async function loadShares() {
  const shares = await api("api/shares");
  sharesBody.innerHTML = "";
  emptyBox.hidden = shares.length > 0;
  for (const share of shares) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${escapeHtml(share.device_name)}</td>
      <td>${escapeHtml(formatDate(share.expires_at))}</td>
      <td><a href="${escapeHtml(share.link)}" target="_blank" rel="noopener">${escapeHtml(share.link)}</a></td>
      <td class="actions">
        <button type="button" data-copy="${escapeHtml(share.link)}">Copy</button>
        <button type="button" class="danger" data-revoke="${share.id}">Revoke</button>
      </td>`;
    sharesBody.appendChild(row);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.hidden = true;
  try {
    const expiration = new Date(expirationInput.value);
    if (Number.isNaN(expiration.getTime())) {
      throw new Error("Choose a valid date and time.");
    }
    await api("api/shares", {
      method: "POST",
      body: JSON.stringify({
        device_id: Number(deviceSelect.value),
        expiration: expiration.toISOString(),
      }),
    });
    await loadShares();
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  }
});

sharesBody.addEventListener("click", async (event) => {
  const target = event.target;
  if (target.dataset.copy) {
    try {
      await navigator.clipboard.writeText(target.dataset.copy);
      target.textContent = "Copied";
    } catch {
      window.prompt("Copy the link:", target.dataset.copy);
    }
    return;
  }
  if (target.dataset.revoke) {
    if (!confirm("Revoke this share? The link will stop working.")) return;
    try {
      await api(`api/shares/${target.dataset.revoke}`, { method: "DELETE" });
      await loadShares();
    } catch (error) {
      alert(error.message);
    }
  }
});

deviceSelect.addEventListener("change", () => {
  loadPosition(deviceSelect.value).catch((error) => console.error(error));
});

(async () => {
  setDefaultExpiration();
  try {
    await loadDevices();
    await loadShares();
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  }
})();
