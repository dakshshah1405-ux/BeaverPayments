"""Controllers for UC-05 Year-End Handoff and UC-07 Manage Members & Roles."""
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import ANY_ROLE, Actor, require_roles
from ..db import get_db
from ..services.handoff import HandoffService
from ..services.members import MemberService

router = APIRouter(prefix="/api", tags=["organization"])


class InviteIn(BaseModel):
    name: str
    email: str
    role: str


class RoleIn(BaseModel):
    role: str


class ApproveIn(BaseModel):
    summary: str
    to_user_id: int


# ---------- UC-07
@router.get("/members")
def members(actor: Actor = Depends(require_roles("treasurer", action="members.list")), db: Session = Depends(get_db)):
    return MemberService(db).list(actor.org_id)


@router.post("/members")
def invite(body: InviteIn, actor: Actor = Depends(require_roles("treasurer", action="members.invite")),
           db: Session = Depends(get_db)):
    out = MemberService(db).invite(actor.org_id, actor.user.id, body.name, body.email, body.role)
    db.commit()
    return out


@router.put("/members/{mid}")
def change_role(mid: int, body: RoleIn, actor: Actor = Depends(require_roles("treasurer", action="members.role")),
                db: Session = Depends(get_db)):
    return MemberService(db).change_role(actor.org_id, actor.user.id, mid, body.role)


@router.delete("/members/{mid}")
def remove(mid: int, actor: Actor = Depends(require_roles("treasurer", action="members.remove")),
           db: Session = Depends(get_db)):
    return MemberService(db).remove(actor.org_id, actor.user.id, mid)


# ---------- UC-05
@router.get("/handoff")
def handoff_status(actor: Actor = Depends(require_roles("treasurer", action="handoff.view")), db: Session = Depends(get_db)):
    return HandoffService(db).status(actor.org_id)


@router.get("/handoff/incoming")
def handoff_incoming(actor: Actor = Depends(require_roles(*ANY_ROLE)), db: Session = Depends(get_db)):
    return {"handoff": HandoffService(db).incoming_for(actor.org_id, actor.user.id)}


@router.post("/handoff")
def handoff_start(actor: Actor = Depends(require_roles("treasurer", action="handoff.start")), db: Session = Depends(get_db)):
    return HandoffService(db).start(actor.org_id, actor.user.id)


@router.post("/handoff/{hid}/approve")
def handoff_approve(hid: int, body: ApproveIn, actor: Actor = Depends(require_roles("treasurer", action="handoff.approve")),
                    db: Session = Depends(get_db)):
    return HandoffService(db).approve(actor.org_id, actor.user.id, hid, body.summary, body.to_user_id)


@router.post("/handoff/{hid}/accept")
def handoff_accept(hid: int, actor: Actor = Depends(require_roles("officer", "member", action="handoff.accept")),
                   db: Session = Depends(get_db)):
    return HandoffService(db).accept(actor.org_id, actor.user.id, hid)


@router.post("/handoff/{hid}/cancel")
def handoff_cancel(hid: int, actor: Actor = Depends(require_roles("treasurer", action="handoff.cancel")),
                   db: Session = Depends(get_db)):
    return HandoffService(db).cancel(actor.org_id, actor.user.id, hid)


@router.get("/handoff/{hid}/report.{kind}")
def handoff_report(hid: int, kind: str, actor: Actor = Depends(require_roles("treasurer", "adviser", action="handoff.report")),
                   db: Session = Depends(get_db)):
    if kind not in ("pdf", "csv"):
        return Response(status_code=404)
    data, mt, name = HandoffService(db).report(actor.org_id, hid, kind)
    return Response(data, media_type=mt, headers={"Content-Disposition": f'attachment; filename="{name}"'})
