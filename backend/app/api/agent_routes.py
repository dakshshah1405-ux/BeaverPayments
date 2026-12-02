"""Controllers for the AI Assistant (UC-06), the Decision Log and the stored rules."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import audit as audit_agent
from ..agents import orchestrator
from ..auth import ANY_ROLE, OFFICERS, Actor, require_roles
from ..db import get_db
from ..models import AgentTask, AuditLog
from ..repositories import AgentRepository, DecisionRepository, RuleRepository

router = APIRouter(prefix="/api", tags=["agents"])


class ChatTurn(BaseModel):
    from_: str = Field(alias="from")  # user | bot
    text: str


class AskIn(BaseModel):
    text: str
    history: list[ChatTurn] = []  # earlier messages on the page, so follow-ups like "what about food?" work


class SuggestionDecision(BaseModel):
    decision: str  # accepted | rejected
    reason: str | None = None


@router.post("/assistant")
def ask(body: AskIn, actor: Actor = Depends(require_roles(*ANY_ROLE)), db: Session = Depends(get_db)):
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "Type a request.")
    history = [{"from": h.from_, "text": h.text} for h in body.history[-10:]]
    res = orchestrator.run(db, actor.org_id, actor.user.id, actor.role, text[:2000], history)
    db.commit()
    return res


@router.post("/suggestions/{sid}/decision")
def decide_suggestion(sid: int, body: SuggestionDecision, actor: Actor = Depends(require_roles(*OFFICERS, "adviser")),
                      db: Session = Depends(get_db)):
    """Generic accept/reject for suggestions that don't change data themselves (e.g. audit answers)."""
    s = AgentRepository(db).suggestion(actor.org_id, sid)
    if s is None:
        raise HTTPException(404, "Suggestion not found")
    if body.decision not in ("accepted", "rejected"):
        raise HTTPException(422, "Decision must be accepted or rejected")
    if s.status != "pending":
        raise HTTPException(409, "Already decided")
    s.status = body.decision
    DecisionRepository(db).record(actor.org_id, f"{s.task.agent_type.title()} Agent: {s.kind}", body.decision,
                                  actor.user.id, body.reason, s.id)
    db.commit()
    return {"id": s.id, "status": s.status}


@router.get("/audit/issues")
def audit_issues(actor: Actor = Depends(require_roles(*OFFICERS, "adviser")), db: Session = Depends(get_db)):
    return audit_agent.find_issues(db, actor.org_id)


@router.get("/decisions")
def decisions(actor: Actor = Depends(require_roles(*OFFICERS, "adviser")), db: Session = Depends(get_db)):
    return [{"id": d.id, "subject": d.subject, "decision": d.decision, "reason": d.reason,
             "by": d.decider.name, "at": d.at.isoformat(), "suggestion_id": d.suggestion_id}
            for d in DecisionRepository(db).list(actor.org_id)]


@router.get("/rules")
def rules(actor: Actor = Depends(require_roles(*ANY_ROLE)), db: Session = Depends(get_db)):
    return [{"code": r.code, "title": r.title, "type": r.rule_type, "category": r.category,
             "threshold_cents": r.threshold_cents, "handbook_ref": r.handbook_ref} for r in RuleRepository(db).active()]


@router.get("/agent-usage")
def agent_usage(actor: Actor = Depends(require_roles("treasurer")), db: Session = Depends(get_db)):
    rows = db.scalars(select(AgentTask).where(AgentTask.org_id == actor.org_id).order_by(AgentTask.id.desc()).limit(50)).all()
    return [{"id": t.id, "agent": t.agent_type, "status": t.status, "error": t.error,
             "input_tokens": t.input_tokens, "output_tokens": t.output_tokens, "at": t.created_at.isoformat()} for t in rows]


@router.get("/audit-log")
def audit_log(actor: Actor = Depends(require_roles("treasurer", "adviser")), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(100)).all()
    return [{"id": a.id, "user_id": a.user_id, "action": a.action, "detail": a.detail, "allowed": a.allowed,
             "at": a.at.isoformat()} for a in rows]
