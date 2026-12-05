"""UC-07 Manage Members & Roles (FR-15). The treasurer invites people by Penn State email and
sets their role. The treasurer role itself only changes through the Year-End Handoff (UC-05).

Invites are in-app for now: the invited person shows up on the sign-in page and joins the first
time they sign in. Email (SendGrid) and Microsoft sign-in would replace this later."""
from __future__ import annotations

import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import AuditLog, Membership, User
from ..repositories import MemberRepository
from .common import Notifier

ASSIGNABLE = ("officer", "member", "adviser")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def view(m: Membership) -> dict:
    return {"id": m.id, "user_id": m.user_id, "name": m.user.name, "email": m.user.psu_email,
            "role": m.role, "status": m.status}


class MemberService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MemberRepository(db)

    def list(self, org_id: int) -> dict:
        members = [view(m) for m in self.repo.list(org_id) if m.status != "removed"]
        history = self.db.scalars(select(AuditLog).where(AuditLog.action.like("member.%"))
                                  .order_by(AuditLog.id.desc()).limit(30)).all()
        return {"members": members,
                "history": [{"action": a.action, "detail": a.detail, "at": a.at.isoformat()} for a in history]}

    def invite(self, org_id: int, by: int, name: str, email: str, role: str) -> dict:
        name, email = name.strip(), email.strip().lower()
        if not name:
            raise HTTPException(422, "Enter the person's name.")
        if not EMAIL.match(email):
            raise HTTPException(422, "Enter a valid email address.")
        if role not in ASSIGNABLE:
            raise HTTPException(422, "Pick officer, member or adviser. The treasurer role changes only through the Year-End Handoff.")
        warning = None
        if not email.endswith("@psu.edu"):
            warning = "This is not a psu.edu address. Members should use their Penn State email."
        user = self.db.scalar(select(User).where(User.psu_email == email))
        if user is None:
            user = User(name=name, psu_email=email)
            self.db.add(user)
            self.db.flush()
        m = self.db.scalar(select(Membership).where(Membership.user_id == user.id, Membership.org_id == org_id))
        if m is not None and m.status != "removed":
            raise HTTPException(409, f"{email} is already in this organization.")
        if m is None:
            m = Membership(user_id=user.id, org_id=org_id, role=role)
            self.db.add(m)
        m.role, m.status, m.active = role, "invited", False
        self.db.flush()
        Notifier(self.db).notify(by, user.id, f"You were invited to join as {role}.")
        audit(self.db, by, "member.invite", f"{user.name} <{email}> invited as {role}")
        return {**view(m), "warning": warning}

    def _get(self, org_id: int, mid: int) -> Membership:
        m = self.db.get(Membership, mid)
        if m is None or m.org_id != org_id or m.status == "removed":
            raise HTTPException(404, "Member not found")
        if m.role in ("treasurer", "viewer"):
            raise HTTPException(422, "The treasurer role changes only through the Year-End Handoff.")
        return m

    def change_role(self, org_id: int, by: int, mid: int, role: str) -> dict:
        m = self._get(org_id, mid)
        if role not in ASSIGNABLE:
            raise HTTPException(422, "Pick officer, member or adviser. The treasurer role changes only through the Year-End Handoff.")
        if m.role == role:
            return view(m)
        old = m.role
        m.role = role
        audit(self.db, by, "member.role", f"{m.user.name}: {old} -> {role}")
        self.db.commit()
        return view(m)

    def remove(self, org_id: int, by: int, mid: int) -> dict:
        m = self._get(org_id, mid)
        m.status, m.active = "removed", False
        audit(self.db, by, "member.remove", f"{m.user.name} ({m.role}) removed")
        self.db.commit()
        return {"id": m.id, "status": m.status}


def join_if_invited(db: Session, user_id: int) -> None:
    """First sign-in of an invited person accepts the invite (UC-07 step 4)."""
    for m in db.scalars(select(Membership).where(Membership.user_id == user_id, Membership.status == "invited")):
        m.status, m.active = "active", True
        audit(db, user_id, "member.join", f"{m.user.name} joined as {m.role}")
