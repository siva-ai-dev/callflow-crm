"""CallFlow CRM: FastAPI app serving the REST API and the web frontend.

Run:  uvicorn app.main:app --reload
UI:   http://localhost:8000
Docs: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import get_settings
from app.database import Base, engine
from app.routers import activity, auth, dashboard, leads

BASE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)  # use Alembic migrations for production schema changes
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_methods=["*"], allow_headers=["*"])
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

for r in (auth.router, leads.router, activity.router, dashboard.router):
    app.include_router(r)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}


# ------------------------------------------------------------- web pages (UI)
# Pages are rendered once; the JavaScript on each page calls the REST API.
def _page(name: str, request: Request, **ctx):
    return templates.TemplateResponse(request, name, {"app_name": settings.app_name, **ctx})


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/dashboard")


@app.get("/login", include_in_schema=False)
def login_page(request: Request):
    return _page("login.html", request)


@app.get("/register", include_in_schema=False)
def register_page(request: Request):
    return _page("register.html", request)


@app.get("/dashboard", include_in_schema=False)
def dashboard_page(request: Request):
    return _page("dashboard.html", request, active="dashboard")


@app.get("/leads", include_in_schema=False)
def leads_page(request: Request):
    return _page("leads.html", request, active="leads")


@app.get("/leads/{lead_id}", include_in_schema=False)
def lead_detail_page(request: Request, lead_id: int):
    return _page("lead_detail.html", request, active="leads", lead_id=lead_id)


@app.get("/followups", include_in_schema=False)
def followups_page(request: Request):
    return _page("followups.html", request, active="followups")
