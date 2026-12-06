from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config
from .api import agent_routes, auth_routes, finance_routes, org_routes
from .db import engine
from .migrate import upgrade

app = FastAPI(title="BeaverPayments API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth_routes.router)
app.include_router(finance_routes.router)
app.include_router(agent_routes.router)
app.include_router(org_routes.router)


@app.on_event("startup")
def _migrate():
    # Alembic migrations keep existing data when the schema changes (backend/alembic/versions).
    upgrade()


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_available": config.ai_available(), "db": engine.dialect.name}
