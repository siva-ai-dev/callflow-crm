from datetime import UTC, datetime, timedelta

from tests.conftest import register

LEAD = {"name": "Aarav Sharma", "phone": "+91 98765 43210", "email": "aarav@example.com",
        "company": "Infotech", "source": "referral"}


def test_health_and_pages(client):
    assert client.get("/health").json() == {"status": "ok"}
    for page in ["/login", "/register", "/dashboard", "/leads", "/leads/1", "/followups"]:
        assert client.get(page).status_code == 200, page


def test_register_login_roles(client):
    _, admin = register(client, "admin@x.com", "Admin")
    _, agent = register(client, "agent@x.com", "Agent")
    assert admin["role"] == "admin" and agent["role"] == "agent"

    assert client.post("/api/auth/register", json={"email": "ADMIN@x.com", "full_name": "Dup",
                                                   "password": "Password@123"}).status_code == 409
    bad = client.post("/api/auth/login", data={"username": "admin@x.com", "password": "wrong-pass"})
    assert bad.status_code == 401
    ok = client.post("/api/auth/login", data={"username": "admin@x.com", "password": "Password@123"})
    assert ok.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {ok.json()['access_token']}"})
    assert me.json()["email"] == "admin@x.com"
    assert client.get("/api/leads").status_code == 401


def test_lead_crud_search_and_validation(client):
    h, _ = register(client, "admin@x.com")
    r = client.post("/api/leads", json=LEAD, headers=h)
    assert r.status_code == 201
    lead = r.json()
    assert lead["status"] == "new" and lead["owner_name"] == "Test User"

    client.post("/api/leads", json={**LEAD, "name": "Diya Reddy", "phone": "9000000000", "email": ""}, headers=h)
    page = client.get("/api/leads?search=diya", headers=h).json()
    assert page["total"] == 1 and page["items"][0]["email"] is None

    upd = client.patch(f"/api/leads/{lead['id']}", json={"status": "qualified", "email": ""}, headers=h).json()
    assert upd["status"] == "qualified" and upd["email"] is None
    assert client.get("/api/leads?status=qualified", headers=h).json()["total"] == 1

    assert client.post("/api/leads", json={**LEAD, "phone": "abc"}, headers=h).status_code == 422
    assert client.delete(f"/api/leads/{lead['id']}", headers=h).status_code == 204
    assert client.get(f"/api/leads/{lead['id']}", headers=h).status_code == 404


def test_agents_only_see_their_own_leads(client):
    admin_h, _ = register(client, "admin@x.com", "Admin")
    a1_h, a1 = register(client, "a1@x.com", "Agent One")
    a2_h, _ = register(client, "a2@x.com", "Agent Two")

    lead = client.post("/api/leads", json=LEAD, headers=a1_h).json()
    assert client.get(f"/api/leads/{lead['id']}", headers=a2_h).status_code == 404
    assert client.get("/api/leads", headers=a2_h).json()["total"] == 0
    assert client.get("/api/leads", headers=admin_h).json()["total"] == 1

    # Agents cannot assign leads to someone else; admins can.
    assert client.post("/api/leads", json={**LEAD, "owner_id": 1}, headers=a1_h).status_code == 403
    assigned = client.post("/api/leads", json={**LEAD, "owner_id": a1["id"]}, headers=admin_h).json()
    assert assigned["owner_id"] == a1["id"]


def test_calls_followups_dashboard_and_export(client):
    h, _ = register(client, "admin@x.com")
    lead = client.post("/api/leads", json=LEAD, headers=h).json()

    call = client.post(f"/api/leads/{lead['id']}/calls",
                       json={"outcome": "connected", "duration_seconds": 300, "notes": "Wants demo"}, headers=h)
    assert call.status_code == 201 and call.json()["called_at"].endswith("Z")
    client.post(f"/api/leads/{lead['id']}/calls", json={"outcome": "no_answer"}, headers=h)

    refreshed = client.get(f"/api/leads/{lead['id']}", headers=h).json()
    assert refreshed["status"] == "contacted"          # auto-advanced by the first call
    assert refreshed["call_count"] == 2
    assert len(client.get(f"/api/leads/{lead['id']}/calls", headers=h).json()) == 2

    past = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    future = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    url = f"/api/leads/{lead['id']}/followups"
    f1 = client.post(url, json={"due_at": past, "note": "Send quote"}, headers=h).json()
    client.post(f"/api/leads/{lead['id']}/followups", json={"due_at": future, "note": "Demo"}, headers=h)
    assert f1["overdue"] is True
    assert len(client.get("/api/followups?state=overdue", headers=h).json()) == 1
    assert len(client.get("/api/followups?state=pending", headers=h).json()) == 2

    done = client.post(f"/api/followups/{f1['id']}/complete", headers=h).json()
    assert done["completed"] is True and done["overdue"] is False

    s = client.get("/api/dashboard/summary", headers=h).json()
    assert s["total_leads"] == 1 and s["calls_last_7_days"] == 2
    assert s["connect_rate"] == 50.0 and s["avg_call_duration_seconds"] == 150
    assert s["followups_pending"] == 1 and s["followups_overdue"] == 0
    assert len(s["calls_per_day"]) == 7 and s["calls_per_day"][-1]["count"] == 2

    csv_leads = client.get("/api/export/leads.csv", headers=h)
    assert csv_leads.headers["content-type"].startswith("text/csv")
    assert "Aarav Sharma" in csv_leads.text and csv_leads.text.startswith("id,name,phone")
    assert "connected" in client.get("/api/export/calls.csv", headers=h).text
