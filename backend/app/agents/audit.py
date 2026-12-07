"""Audit Agent (FR-11): finds possible duplicate receipts and over-budget line items.
Detection is plain code so it is repeatable; Claude only writes the short explanation."""
from sqlalchemy.orm import Session

from .. import config
from ..models import Expense
from ..repositories import BudgetRepository, ExpenseRepository
from ..rules.engine import money
from . import gateway
from .base import finish, start_task, suggest


def expense_flags(db: Session, e: Expense) -> list[str]:
    """Flags shown next to a pending expense on the Approvals page."""
    out = []
    r = e.receipt
    if r is not None:
        dups = ExpenseRepository(db).duplicates_of(e.org_id, r.store, r.total_cents, r.purchase_date, exclude_id=e.id)
        if dups:
            out.append(f"Possible duplicate of expense #{dups[0].id} (same store, date and total).")
    li = e.line_item
    if li is not None:
        spent = BudgetRepository(db).spent_by_line_item(li.budget_id).get(li.id, 0)
        remaining = li.planned_cents - spent
        if e.amount_cents > remaining:
            out.append(f"{li.category} has {money(max(remaining, 0))} left; this expense is {money(e.amount_cents)}.")
    ev = e.event
    if ev is not None and ev.planned_cents is not None:
        from ..repositories import EventRepository
        left = ev.planned_cents - EventRepository(db).spent_by_event(e.org_id).get(ev.id, 0)
        if e.amount_cents > left:
            out.append(f"{ev.name} has {money(max(left, 0))} left of its {money(ev.planned_cents)} budget; "
                       f"this is {money(e.amount_cents)}.")
    return out


def find_issues(db: Session, org_id: int) -> list[dict]:
    issues = []
    brepo = BudgetRepository(db)
    for b in brepo.list(org_id):
        spent = brepo.spent_by_line_item(b.id)
        for li in b.line_items:
            s = spent.get(li.id, 0)
            if s > li.planned_cents:
                issues.append({"type": "over_budget", "text": f"{b.semester} {li.category}: spent {money(s)} of {money(li.planned_cents)} planned."})
    for e in ExpenseRepository(db).list(org_id, statuses=("pending", "waiting_adviser", "approved", "paid")):
        for f in expense_flags(db, e):
            if f.startswith("Possible duplicate"):
                issues.append({"type": "duplicate", "text": f"Expense #{e.id} ({money(e.amount_cents)}): {f}"})
    return issues


def handoff_summary(db: Session, org_id: int, user_id: int, facts: str) -> dict:
    """UC-05 step 3: draft the handoff summary from facts gathered in code. The treasurer edits it."""
    task = start_task(db, org_id, user_id, "audit", {"kind": "handoff_summary"})
    fallback = "What was spent:\n" + facts + "\n\nOpen issues:\n- None blocking the handoff.\n\nNotes for next year:\n- "
    try:
        out = gateway.structured(
            task,
            "You are the Audit Agent in BeaverPayments. Write a year-end handoff summary for the next student "
            "treasurer using only the facts given. Use three short sections with these headings: 'What was spent', "
            "'Open issues', 'Notes for next year'. Plain text, short bullet points starting with '- ', no markdown "
            "bold. Don't invent numbers or events.",
            f"Facts:\n{facts}",
            {"type": "object", "properties": {"summary": {"type": "string"}},
             "required": ["summary"], "additionalProperties": False},
            effort="low", max_tokens=2000, model=config.MODEL_AUDIT)
        text, mode = out["summary"].strip(), "agent"
        finish(task)
    except gateway.AIUnavailable as e:
        text, mode = fallback, "manual"
        finish(task, "degraded", str(e))
    s = suggest(db, task, "handoff_summary", {"text": text})
    return {"text": text, "mode": mode, "suggestion_id": s.id}


def run(db: Session, org_id: int, user_id: int) -> dict:
    task = start_task(db, org_id, user_id, "audit", {})
    issues = find_issues(db, org_id)
    if not issues:
        finish(task)
        text = "No duplicate receipts or over-budget line items were found."
    else:
        listing = "\n".join(f"- {i['text']}" for i in issues)
        try:
            out = gateway.structured(
                task,
                "You are the Audit Agent in ClubLedger. Explain these findings to a student treasurer in 2-4 short "
                "sentences and say what to check first. Don't add findings that aren't listed.",
                f"Findings:\n{listing}",
                {"type": "object", "properties": {"explanation": {"type": "string"}},
                 "required": ["explanation"], "additionalProperties": False},
                effort="low", max_tokens=1500, model=config.MODEL_AUDIT)
            text = out["explanation"]
            finish(task)
        except gateway.AIUnavailable as e:
            text = f"{len(issues)} issue(s) found (AI summary unavailable: {e})."
            finish(task, "degraded", str(e))
    s = suggest(db, task, "answer", {"text": text, "issues": issues})
    return {"text": text, "issues": issues, "suggestion_id": s.id, "task_id": task.id}
