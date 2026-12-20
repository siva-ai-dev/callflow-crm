// Follow-ups page with state tabs.
let currentState = "pending";

async function load() {
  const items = await api(`/api/followups?state=${currentState}`);
  document.getElementById("followup-list").innerHTML = items.length
    ? items.map((f) => `<li class="${f.completed ? "done" : ""}">
        <div><a href="/leads/${f.lead_id}"><strong>${esc(f.lead_name)}</strong></a> · ${esc(f.note)}</div>
        <div class="small ${f.overdue ? "text-danger" : "muted"}">
          ${f.completed ? `Completed ${fmtDate(f.completed_at)}` : `${f.overdue ? "Overdue · " : "Due "}${fmtDate(f.due_at)}`}
        </div>
        ${f.completed ? "" : `<button class="btn btn-small" data-complete="${f.id}">Mark done</button>`}
      </li>`).join("")
    : `<li class="muted">Nothing here.</li>`;
}

document.getElementById("tabs").addEventListener("click", (e) => {
  const tab = e.target.closest(".tab");
  if (!tab) return;
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t === tab));
  currentState = tab.dataset.state;
  load().catch((err) => toast(err.message, true));
});

document.getElementById("followup-list").addEventListener("click", async (e) => {
  const id = e.target.dataset.complete;
  if (!id) return;
  try {
    await api(`/api/followups/${id}/complete`, { method: "POST" });
    toast("Follow-up completed");
    load();
  } catch (err) { toast(err.message, true); }
});

load().catch((e) => toast(e.message, true));
