from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import config
from ..audit import audit
from ..auth import Actor, current_actor, make_token
from ..db import get_db
from ..models import User
from ..repositories import MemberRepository
from ..services.members import join_if_invited

router = APIRouter(prefix="/api/auth", tags=["auth"])


class DevLogin(BaseModel):
    user_id: int


@router.get("/dev-users")
def dev_users(db: Session = Depends(get_db)):
    """Seeded accounts for the dev login page (AUTH_MODE=dev only)."""
    if config.AUTH_MODE != "dev":
        raise HTTPException(404)
    return [{"id": u.id, "name": u.name, "role": m.role, "org": m.org.name, "invited": m.status == "invited"}
            for u, m in MemberRepository(db).all_users_with_roles() if m.status != "removed"]


@router.post("/dev-login")
def dev_login(body: DevLogin, db: Session = Depends(get_db)):
    if config.AUTH_MODE != "dev":
        raise HTTPException(404)
    u = db.get(User, body.user_id)
    if u is None:
        raise HTTPException(404, "No such user")
    join_if_invited(db, u.id)   # UC-07: first sign-in accepts the invite
    audit(db, u.id, "login", "dev login")
    return {"token": make_token(u.id)}


@router.get("/me")
def me(actor: Actor = Depends(current_actor)):
    return {"id": actor.user.id, "name": actor.user.name, "role": actor.role,
            "org": {"id": actor.org_id, "name": actor.membership.org.name,
                    "adviser_limit_cents": actor.membership.org.adviser_limit_cents,
                    "require_adviser_signoff": actor.membership.org.require_adviser_signoff},
            "ai_available": config.ai_available()}
