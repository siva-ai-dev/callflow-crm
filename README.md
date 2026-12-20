# CallFlow CRM

A full-stack CRM for managing leads and customer calls in one workflow. Built with Python and FastAPI, a SQL database, a REST API, and an HTML/CSS/JavaScript frontend. Ships with Docker.

## Features

- **User authentication:** JWT login with bcrypt-hashed passwords. Two roles: admin and agent.
- **Lead management:** create, edit, assign and delete leads. Search, filter by status or source, sort and paginate.
- **Call history:** log inbound and outbound calls with an outcome, duration and notes. The first call moves a new lead to "contacted" automatically.
- **Follow-up tracking:** schedule follow-ups, see what's pending, overdue or due today, and mark them done.
- **Dashboard analytics:** totals, pipeline by status, win rate, calls per day, connect rate and overdue follow-ups.
- **CSV export:** download leads (filtered by status) and the full call log.
- **Access control:** agents see only their own leads. Admins see everything and can reassign leads.
- **REST API:** documented automatically with Swagger at `/docs`.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic v2 |
| Database | SQLite (development) or PostgreSQL (Docker and production) |
| Auth | JWT (PyJWT) and bcrypt |
| Frontend | Jinja2 templates, HTML, CSS, vanilla JavaScript, Chart.js |
| DevOps | Docker, Docker Compose, GitHub Actions CI |
| Testing | pytest, FastAPI TestClient |

## Project structure

```
app/
  main.py            FastAPI app, page routes, static files
  config.py          settings from environment / .env
  database.py        SQLAlchemy engine and session
  models.py          User, Lead, Call, FollowUp tables
  schemas.py         request and response validation
  security.py        password hashing and JWT
  deps.py            current user, roles, lead access rules
  routers/
    auth.py          register, login, users
    leads.py         lead CRUD, search and filters
    activity.py      calls and follow-ups
    dashboard.py     analytics and CSV export
  templates/         HTML pages
  static/            CSS and JavaScript
scripts/seed.py      demo data
tests/               API tests
```

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python -m scripts.seed             # optional demo data
uvicorn app.main:app --reload
```

Open http://localhost:8000. The API docs are at http://localhost:8000/docs.

The seed script creates three demo logins. All use the password `Password@123`.

| Email | Role |
|---|---|
| admin@callflow.dev | admin |
| ravi@callflow.dev | agent |
| anjali@callflow.dev | agent |

Without demo data, register at `/register`. The first account becomes the admin.

## Run with Docker (PostgreSQL)

```bash
docker compose up --build
docker compose exec app python -m scripts.seed   # optional demo data
```

## API overview

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/auth/register | Create an account |
| POST | /api/auth/login | Log in and get a token (form: username, password) |
| GET | /api/auth/me | Current user |
| GET | /api/users | List users |
| PATCH | /api/users/{id} | Change a user's role or status (admin only) |
| GET | /api/leads | List leads. Query options: `status`, `source`, `search`, `sort`, `page`, `size` |
| POST | /api/leads | Create a lead |
| GET / PATCH / DELETE | /api/leads/{id} | Read, update or delete a lead |
| POST / GET | /api/leads/{id}/calls | Log a call, or get a lead's call history |
| GET | /api/calls?days=7 | Recent calls |
| POST / GET | /api/leads/{id}/followups | Add or list a lead's follow-ups |
| GET | /api/followups?state=pending | List follow-ups. `state` is pending, overdue, today, completed or all |
| POST | /api/followups/{id}/complete | Mark a follow-up done |
| GET | /api/dashboard/summary | Dashboard metrics |
| GET | /api/export/leads.csv | Export leads |
| GET | /api/export/calls.csv | Export calls |

Example:

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/auth/login \
  -d "username=admin@callflow.dev&password=Password@123" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -X POST localhost:8000/api/leads -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Aarav Sharma","phone":"+91 98765 43210","source":"referral"}'
```

## Tests

```bash
pytest -q
```

## Possible next steps

- Alembic migrations
- Email or WhatsApp reminders for follow-ups
- Click-to-call integration (Twilio or Exotel)
- Bulk CSV import of leads
