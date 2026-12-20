// Lead detail: edit, status changes, call logging and follow-ups.
const editForm = document.getElementById("edit-form");
const statusSelect = document.getElementById("status-select");

async function loadLead() {
  const lead = await api(`/api/leads/${LEAD_ID}`);
  document.getElementById("lead-name").textContent = lead.name;
  document.title = `${lead.name} · CallFlow CRM`;
  statusSelect.value = lead.status;
  for (const field of ["name", "phone", "email", "company", "source", "notes"]) {
    editForm.elements[field].value = lead[field] ?? "";
  }
  await fillOwnerSelect(document.getElementById("owner-select"), lead.owner_id);
  document.getElementById("meta").textContent =
    `Owner: ${lead.owner_name} · Created ${fmtDate(lead.created_at)} · Updated ${fmtDate(lead.updated_at)}`;
}

async function loadCalls() {
  const calls = await api(`/api/leads/${LEAD_ID}/calls`);
  document.getElementById("call-list").innerHTML = calls.length
    ? calls.map((c) => `<li>
        <div>${badge(c.outcome)} <span class="small">${esc(label(c.direction))} · ${fmtDuration(c.duration_seconds)}</span></div>
        <div class="muted small">${fmtDate(c.called_at)} · ${esc(c.user_name)}</div>
        ${c.notes ? `<div class="note">${esc(c.notes)}</div>` : ""}
      </li>`).join("")
    : `<li class="muted">No calls logged yet.</li>`;
}

async function loadFollowups() {
  const items = await api(`/api/leads/${LEAD_ID}/followups`);
  document.getElementById("followup-list").innerHTML = items.length
    ? items.map((f) => `<li class="${f.completed ? "done" : ""}">
        <div>${esc(f.note)}</div>
        <div class="small ${f.overdue ? "text-danger" : "muted"}">
          ${f.completed ? `Done ${fmtDate(f.completed_at)}` : `${f.overdue ? "Overdue · " : "Due "}${fmtDate(f.due_at)}`}
        </div>
        ${f.completed ? "" : `<button class="btn btn-small" data-complete="${f.id}">Mark done</button>`}
      </li>`).join("")
    : `<li class="muted">No follow-ups scheduled.</li>`;
}

const reload = () => Promise.all([loadLead(), loadCalls(), loadFollowups()]).catch((e) => toast(e.message, true));

statusSelect.addEventListener("change", async () => {
  try {
    await api(`/api/leads/${LEAD_ID}`, { method: "PATCH", body: { status: statusSelect.value } });
    toast(`Status changed to ${label(statusSelect.value)}`);
    loadLead();
  } catch (e) { toast(e.message, true); }
});

editForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = formData(editForm);
  if (body.owner_id) body.owner_id = Number(body.owner_id); else delete body.owner_id;
  try {
    await api(`/api/leads/${LEAD_ID}`, { method: "PATCH", body });
    toast("Lead saved");
    loadLead();
  } catch (err) { toast(err.message, true); }
});

document.getElementById("call-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = formData(e.target);
  const body = {
    direction: f.direction, outcome: f.outcome, notes: f.notes || null,
    duration_seconds: Math.round(Number(f.minutes || 0) * 60),
    called_at: localInputToISO(f.called_at),
  };
  try {
    await api(`/api/leads/${LEAD_ID}/calls`, { method: "POST", body });
    e.target.reset();
    toast("Call logged");
    reload();
  } catch (err) { toast(err.message, true); }
});

document.getElementById("followup-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = formData(e.target);
  try {
    await api(`/api/leads/${LEAD_ID}/followups`, {
      method: "POST", body: { due_at: localInputToISO(f.due_at), note: f.note },
    });
    e.target.reset();
    toast("Follow-up scheduled");
    loadFollowups();
  } catch (err) { toast(err.message, true); }
});

document.getElementById("followup-list").addEventListener("click", async (e) => {
  const id = e.target.dataset.complete;
  if (!id) return;
  try {
    await api(`/api/followups/${id}/complete`, { method: "POST" });
    toast("Follow-up completed");
    loadFollowups();
  } catch (err) { toast(err.message, true); }
});

document.getElementById("delete-lead").addEventListener("click", async () => {
  if (!confirm("Delete this lead with all its calls and follow-ups?")) return;
  try {
    await api(`/api/leads/${LEAD_ID}`, { method: "DELETE" });
    location.href = "/leads";
  } catch (err) { toast(err.message, true); }
});

reload();
