"""Authentication and role-based access control.

AUTH_MODE=dev: the login page lists seeded users and signs a token for the chosen one.
AUTH_MODE=microsoft: reserved for Microsoft Entra ID (OAuth 2.0); needs an app
registration, so it is not enabled for the class demo. Either way, every endpoint goes
through `require_roles`, so the role checks do not depend on how the user signed in.
"""
import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .audit import audit
from .db import get_db
from .models import Membership, User

TOKEN_TTL = 12 * 3600


def _sign(payload: bytes) -> str:
    return hmac.new(config.SECRET_KEY.encode(), payload, hashlib.sha256).hexdigest()


def make_token(user_id: int) -> str:
    body = json.dumps({"uid": user_id, "exp": int(time.time()) + TOKEN_TTL}).encode()
    b64 = base64.urlsafe_b64encode(body).decode().rstrip("=")
    return f"{b64}.{_sign(body)}"


def read_token(token: str) -> int | None:
    try:
        b64, sig = token.split(".", 1)
        body = base64.urlsafe_b64decode(b64 + "=" * (-len(b64) % 4))
    except (ValueError, TypeError):
        return None
    if not hmac.compare_digest(sig, _sign(body)):
        return None
    data = json.loads(body)
    if data.get("exp", 0) < time.time():
        return None
    return int(data["uid"])


@dataclass
class Actor:
    user: User
    membership: Membership

    @property
    def role(self) -> str:
        return self.membership.role

    @property
    def org_id(self) -> int:
        return self.membership.org_id


def current_actor(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> Actor:
    token = authorization.removeprefix("Bearer ").strip()
    uid = read_token(token) if token else None
    if uid is None:
        raise HTTPException(401, "Not signed in")
    user = db.get(User, uid)
    m = db.scalar(select(Membership).where(Membership.user_id == uid, Membership.active.is_(True)))
    if user is None or m is None:
        raise HTTPException(401, "No active membership")
    return Actor(user=user, membership=m)


def require_roles(*roles: str, action: str = ""):
    """Dependency factory: allow only the given roles; denied attempts are written to the audit log."""

    def dep(request: Request, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)) -> Actor:
        # A former treasurer keeps read-only access after the handoff (UC-05 step 6).
        read_only_ok = actor.role == "viewer" and request.method == "GET" and READ_ONLY_OK in roles
        if actor.role not in roles and not read_only_ok:
            audit(db, actor.user.id, action or "access", f"denied for role {actor.role}", allowed=False)
            raise HTTPException(403, f"Your role ({actor.role}) can't do this.")
        return actor

    return dep


READ_ONLY_OK = "member"   # viewers may GET anything a member may GET
ANY_ROLE = ("treasurer", "officer", "member", "adviser")
OFFICERS = ("treasurer", "officer")
