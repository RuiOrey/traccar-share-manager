const $ = (selector) => document.querySelector(selector);

const deviceSelect = $("#device");
const hoursInput = $("#hours");
const form = $("#create-form");
const errorBox = $("#create-error");
const sharesBody = $("#shares-body");
const emptyBox = $("#empty");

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

async function loadDevices() {
  const devices = await api("/api/devices");
  deviceSelect.innerHTML = "";
  for (const device of devices) {
    const option = document.createElement("option");
    option.value = device.id;
    option.textContent = `${device.name || device.uniqueId} (${device.status || "?"})`;
    deviceSelect.appendChild(option);
  }
}

async function loadShares() {
  const shares = await api("/api/shares");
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
    await api("/api/shares", {
      method: "POST",
      body: JSON.stringify({
        device_id: Number(deviceSelect.value),
        hours: Number(hoursInput.value),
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
      await api(`/api/shares/${target.dataset.revoke}`, { method: "DELETE" });
      await loadShares();
    } catch (error) {
      alert(error.message);
    }
  }
});

(async () => {
  try {
    await loadDevices();
    await loadShares();
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  }
})();
