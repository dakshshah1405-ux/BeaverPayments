"""Shared bookkeeping for every agent: one AgentTask per run, one AgentSuggestion per output.
Agents never change business data; a person accepts or rejects each suggestion and that
decision goes to the Decision Log (FR-14, G5)."""
from sqlalchemy.orm import Session

from ..models import AgentSuggestion, AgentTask


def start_task(db: Session, org_id: int, user_id: int, agent_type: str, input_: dict) -> AgentTask:
    task = AgentTask(org_id=org_id, created_by=user_id, agent_type=agent_type, input=input_, status="running")
    db.add(task)
    db.flush()
    return task


def suggest(db: Session, task: AgentTask, kind: str, content: dict, citations: list | None = None,
            confidence: float | None = None) -> AgentSuggestion:
    s = AgentSuggestion(task_id=task.id, kind=kind, content=content, citations=citations or [],
                        confidence=confidence, status="pending")
    db.add(s)
    db.flush()
    return s


def finish(task: AgentTask, status: str = "done", error: str | None = None) -> None:
    task.status = status
    task.error = error
