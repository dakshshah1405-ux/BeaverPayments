"""Settings read from environment variables (or backend/.env)."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env = BACKEND_DIR / ".env"
    if not env.exists():
        env = BACKEND_DIR.parent / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

# PostgreSQL in Docker Compose: postgresql+psycopg://clubledger:clubledger@db:5432/clubledger
DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{(BACKEND_DIR / 'clubledger.db').as_posix()}")
UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", BACKEND_DIR / "uploads"))
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
AUTH_MODE = os.environ.get("AUTH_MODE", "dev")          # dev | microsoft
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
# One model per agent; each can be changed in .env without code changes.
AI_MODEL = os.environ.get("AI_MODEL", "claude-sonnet-5-5")                      # default for anything unlisted
# AI Assistant chat agent. Haiku skipped the lookup tools and returned empty answers in testing.
MODEL_ASSISTANT = os.environ.get("MODEL_ASSISTANT", "claude-sonnet-5-5")
MODEL_RECEIPT = os.environ.get("MODEL_RECEIPT", "claude-haiku-5-5")             # simple extraction from a photo
MODEL_COMPLIANCE = os.environ.get("MODEL_COMPLIANCE", "claude-sonnet-5-5")      # switch to claude-opus-5-5 if the eval misses 90%
MODEL_PLANNER = os.environ.get("MODEL_PLANNER", "claude-sonnet-5-5")
MODEL_AUDIT = os.environ.get("MODEL_AUDIT", "claude-sonnet-5-5")
AI_ENABLED = os.environ.get("AI_ENABLED", "true").lower() == "true" and bool(ANTHROPIC_API_KEY)
CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")


def ai_available() -> bool:
    """Re-read at call time so tests can switch the AI off."""
    return os.environ.get("AI_ENABLED", "true").lower() == "true" and bool(os.environ.get("ANTHROPIC_API_KEY"))
