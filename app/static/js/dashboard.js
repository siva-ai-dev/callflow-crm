// Dashboard: KPI cards, charts, due follow-ups and recent calls.
const STATUS_COLORS = {
  new: "#64748b", contacted: "#0ea5e9", qualified: "#8b5cf6",
  proposal: "#f59e0b", won: "#16a34a", lost: "#dc2626",
};

function kpi(title, value, hint = "") {
  return `<div class="card kpi"><div class="kpi-title">${esc(title)}</div>
          <div class="kpi-value">${esc(value)}</div><div class="kpi-hint">${esc(hint)}</div></div>`;
}

async function loadDashboard() {
  const s = await api("/api/dashboard/summary");

  document.getElementById("kpis").innerHTML = [
    kpi("Total leads", s.total_leads, `${s.new_leads_this_week} new this week`),
    kpi("Open pipeline", s.open_leads, "not won or lost"),
    kpi("Win rate", `${s.win_rate}%`, "won ÷ closed"),
    kpi("Calls (7 days)", s.calls_last_7_days, `${s.calls_today} today`),
    kpi("Connect rate", `${s.connect_rate}%`, `avg ${fmtDuration(s.avg_call_duration_seconds)}`),
    kpi("Follow-ups overdue", s.followups_overdue, `${s.followups_due_today} due today`),
  ].join("");

  if (window.Chart) {
    new Chart(document.getElementById("calls-chart"), {
      type: "bar",
      data: {
        labels: s.calls_per_day.map((d) => new Date(d.date + "T00:00:00").toLocaleDateString(undefined, { weekday: "short" })),
        datasets: [{ label: "Calls", data: s.calls_per_day.map((d) => d.count), backgroundColor: "#2563eb", borderRadius: 6 }],
      },
      options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } },
    });

    const statuses = Object.keys(s.leads_by_status);
    new Chart(document.getElementById("status-chart"), {
      type: "doughnut",
      data: {
        labels: statuses.map(label),
        datasets: [{ data: statuses.map((k) => s.leads_by_status[k]), backgroundColor: statuses.map((k) => STATUS_COLORS[k]) }],
      },
      options: { plugins: { legend: { position: "right" } } },
    });
  }
}

async function loadDue() {
  const items = await api("/api/followups?state=pending&limit=6");
  document.getElementById("due-list").innerHTML = items.length
    ? items.map((f) => `<li><a href="/leads/${f.lead_id}">${esc(f.lead_name)}</a> · ${esc(f.note)}
        <span class="${f.overdue ? "text-danger" : "muted"} small">${f.overdue ? "Overdue · " : ""}${fmtDate(f.due_at)}</span></li>`).join("")
    : `<li class="muted">Nothing pending 🎉</li>`;
}

async function loadRecentCalls() {
  const calls = await api("/api/calls?days=7&limit=6");
  document.getElementById("recent-calls").innerHTML = calls.length
    ? calls.map((c) => `<li><a href="/leads/${c.lead_id}">${esc(c.lead_name)}</a> · ${badge(c.outcome)}
        <span class="muted small">${fmtDate(c.called_at)} · ${fmtDuration(c.duration_seconds)} · ${esc(c.user_name)}</span></li>`).join("")
    : `<li class="muted">No calls in the last 7 days.</li>`;
}

Promise.all([loadDashboard(), loadDue(), loadRecentCalls()]).catch((e) => toast(e.message, true));
