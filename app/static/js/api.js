// Shared helpers: auth token, API calls, formatting, toasts.
const Auth = {
  get token() { return localStorage.getItem("cf_token"); },
  get user() { try { return JSON.parse(localStorage.getItem("cf_user")); } catch { return null; } },
  save(data) {
    localStorage.setItem("cf_token", data.access_token);
    localStorage.setItem("cf_user", JSON.stringify(data.user));
  },
  logout() {
    localStorage.removeItem("cf_token");
    localStorage.removeItem("cf_user");
    location.href = "/login";
  },
  isAdmin() { return this.user?.role === "admin"; },
};

async function api(path, { method = "GET", body, form, raw = false } = {}) {
  const headers = {};
  if (Auth.token) headers["Authorization"] = `Bearer ${Auth.token}`;
  let payload;
  if (form) {
    payload = new URLSearchParams(form);
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(path, { method, headers, body: payload });
  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    Auth.logout();
    throw new Error("Session expired");
  }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      msg = Array.isArray(err.detail)
        ? err.detail.map((d) => `${d.loc.slice(-1)[0]}: ${d.msg}`).join("; ")
        : err.detail || msg;
    } catch { /* not JSON */ }
    throw new Error(msg);
  }
  if (raw) return res;
  return res.status === 204 ? null : res.json();
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

const label = (v) => String(v ?? "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
const badge = (status) => `<span class="badge badge-${esc(status)}">${esc(label(status))}</span>`;

function fmtDate(iso, withTime = true) {
  if (!iso) return "—";
  const d = new Date(iso);
  return withTime
    ? d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })
    : d.toLocaleDateString(undefined, { dateStyle: "medium" });
}

function fmtDuration(seconds) {
  if (!seconds) return "0m";
  const m = Math.floor(seconds / 60), s = seconds % 60;
  return s ? `${m}m ${s}s` : `${m}m`;
}

// datetime-local input value (local time) -> ISO string in UTC
const localInputToISO = (v) => (v ? new Date(v).toISOString() : null);

function toast(message, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.className = `toast ${isError ? "toast-error" : ""}`;
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.add("hidden"), 3000);
}

function formData(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function initShell() {
  if (!Auth.token) { location.href = "/login"; return; }
  const u = Auth.user;
  document.getElementById("current-user").textContent = u ? `${u.full_name} (${u.role})` : "";
  document.getElementById("logout-btn").addEventListener("click", () => Auth.logout());
  if (Auth.isAdmin()) document.querySelectorAll(".admin-only").forEach((el) => el.classList.remove("hidden"));
}

async function fillOwnerSelect(select, selectedId) {
  if (!Auth.isAdmin() || !select) return;
  const users = await api("/api/users");
  select.innerHTML = users.filter((u) => u.is_active)
    .map((u) => `<option value="${u.id}">${esc(u.full_name)} (${esc(u.role)})</option>`).join("");
  select.value = String(selectedId ?? Auth.user.id);
}
