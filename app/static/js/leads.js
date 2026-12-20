// Leads list: filters, search, pagination, create dialog and CSV export.
const state = { page: 1, size: 20, total: 0 };
const filtersForm = document.getElementById("filters");
const dialog = document.getElementById("lead-dialog");
const leadForm = document.getElementById("lead-form");

function currentFilters() {
  const params = new URLSearchParams();
  for (const [k, v] of new FormData(filtersForm).entries()) if (v) params.set(k, v);
  return params;
}

async function loadLeads() {
  const params = currentFilters();
  params.set("page", state.page);
  params.set("size", state.size);
  const data = await api(`/api/leads?${params}`);
  state.total = data.total;

  document.getElementById("lead-rows").innerHTML = data.items.length
    ? data.items.map((l) => `
      <tr class="clickable" data-id="${l.id}">
        <td><strong>${esc(l.name)}</strong><div class="muted small">${esc(l.email || "")}</div></td>
        <td>${esc(l.phone)}</td>
        <td>${esc(l.company || "—")}</td>
        <td>${badge(l.status)}</td>
        <td>${esc(label(l.source))}</td>
        <td>${esc(l.owner_name || "")}</td>
        <td>${l.call_count}</td>
        <td>${fmtDate(l.last_call_at, false)}</td>
        <td>${l.pending_followups ? `<span class="pill">${l.pending_followups} pending</span>` : "—"}</td>
      </tr>`).join("")
    : `<tr><td colspan="9" class="muted">No leads match these filters.</td></tr>`;

  const pages = Math.max(1, Math.ceil(state.total / state.size));
  document.getElementById("page-info").textContent = `Page ${state.page} of ${pages} · ${state.total} leads`;
  document.getElementById("prev").disabled = state.page <= 1;
  document.getElementById("next").disabled = state.page >= pages;
}

let searchTimer;
filtersForm.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => { state.page = 1; loadLeads().catch((e) => toast(e.message, true)); }, 300);
});
filtersForm.addEventListener("submit", (e) => e.preventDefault());

document.getElementById("prev").onclick = () => { state.page--; loadLeads(); };
document.getElementById("next").onclick = () => { state.page++; loadLeads(); };
document.getElementById("lead-rows").addEventListener("click", (e) => {
  const row = e.target.closest("tr[data-id]");
  if (row) location.href = `/leads/${row.dataset.id}`;
});

// ---- create lead
async function openDialog() {
  leadForm.reset();
  document.getElementById("lead-error").textContent = "";
  await fillOwnerSelect(document.getElementById("owner-select"));
  dialog.showModal();
}
document.getElementById("new-lead-btn").onclick = openDialog;
document.getElementById("cancel-lead").onclick = () => dialog.close();

leadForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = formData(leadForm);
  if (body.owner_id) body.owner_id = Number(body.owner_id); else delete body.owner_id;
  try {
    const lead = await api("/api/leads", { method: "POST", body });
    dialog.close();
    toast(`Lead "${lead.name}" created`);
    state.page = 1;
    loadLeads();
  } catch (err) {
    document.getElementById("lead-error").textContent = err.message;
  }
});

// ---- export (fetch with auth header, then trigger a download)
document.getElementById("export-btn").onclick = async () => {
  try {
    const params = new URLSearchParams();
    const status = new FormData(filtersForm).get("status");
    if (status) params.set("status", status);
    const res = await api(`/api/export/leads.csv?${params}`, { raw: true });
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: "leads.csv" });
    a.click();
    URL.revokeObjectURL(url);
  } catch (err) {
    toast(err.message, true);
  }
};

loadLeads().catch((e) => toast(e.message, true));
if (new URLSearchParams(location.search).get("new")) openDialog();
