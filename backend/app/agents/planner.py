"""Planner Agent (FR-02): drafts semester line items from last year's budget and actual spending.
The treasurer accepts, edits or rejects each line before the budget is saved."""
from sqlalchemy.orm import Session

from .. import config
from ..repositories import BudgetRepository
from . import gateway
from .base import finish, start_task, suggest

SYSTEM = """You are the Planner Agent in ClubLedger. Draft line items for a student organization's semester \
budget from last year's planned amounts and what was actually spent. Keep categories the organization used. \
Where spending was well under plan, lower the amount; where it went over, raise it a little. Round to the \
nearest $25. Give a one-sentence reason for each line that mentions last year's numbers. Don't add new \
categories unless the notes ask for them."""

SCHEMA = {
    "type": "object",
    "properties": {
        "line_items": {"type": "array", "items": {
            "type": "object",
            "properties": {"category": {"type": "string"}, "amount": {"type": "number"}, "reason": {"type": "string"}},
            "required": ["category", "amount", "reason"], "additionalProperties": False}},
        "notes": {"type": "string"},
    },
    "required": ["line_items", "notes"],
    "additionalProperties": False,
}


def history(db: Session, org_id: int, exclude_semester: str | None = None) -> list[dict]:
    repo = BudgetRepository(db)
    out = []
    for b in repo.list(org_id):
        if b.semester == exclude_semester:
            continue
        spent = repo.spent_by_line_item(b.id)
        out.append({"semester": b.semester,
                    "lines": [{"category": li.category, "planned": li.planned_cents / 100,
                               "spent": spent.get(li.id, 0) / 100} for li in b.line_items]})
    return out


def run(db: Session, org_id: int, user_id: int, semester: str, notes: str = "") -> dict:
    """Returns {"mode": "agent"|"none"|"manual", "suggestions": [...], "notes": str, "task_id": int}."""
    hist = history(db, org_id, exclude_semester=semester)
    task = start_task(db, org_id, user_id, "planner", {"semester": semester})
    if not hist:
        finish(task)
        return {"mode": "none", "suggestions": [], "task_id": task.id,
                "notes": "There is no earlier budget to learn from, so start from the suggested categories."}
    prompt = (f"Draft the {semester} budget.\nHistory (dollars): {hist}\n"
              f"Treasurer notes: {gateway.scrub(notes) or 'none'}")
    try:
        out = gateway.structured(task, SYSTEM, prompt, SCHEMA, effort="low", max_tokens=4000,
                                 model=config.MODEL_PLANNER)
    except gateway.AIUnavailable as e:
        finish(task, "degraded", str(e))
        last = hist[0]
        sugg = []
        for line in last["lines"]:
            s = suggest(db, task, "budget_line", {"category": line["category"], "amount": line["planned"],
                                                  "reason": f"Copied from {last['semester']} (AI unavailable)."})
            sugg.append({"suggestion_id": s.id, **s.content})
        return {"mode": "manual", "suggestions": sugg, "task_id": task.id,
                "notes": f"AI drafting is unavailable ({e}); last semester's lines were copied instead."}
    finish(task)
    sugg = []
    for line in out.get("line_items", []):
        amt = max(0.0, round(float(line["amount"]), 2))
        s = suggest(db, task, "budget_line", {"category": line["category"].strip(), "amount": amt,
                                              "reason": line["reason"]})
        sugg.append({"suggestion_id": s.id, **s.content})
    return {"mode": "agent", "suggestions": sugg, "notes": out.get("notes", ""), "task_id": task.id}
