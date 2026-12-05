from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import Budget, LineItem
from ..repositories import AgentRepository, BudgetRepository, DecisionRepository


def budget_view(repo: BudgetRepository, b: Budget) -> dict:
    spent = repo.spent_by_line_item(b.id)
    lines = []
    for li in b.line_items:
        s = spent.get(li.id, 0)
        lines.append({"id": li.id, "category": li.category, "planned_cents": li.planned_cents,
                      "spent_cents": s, "remaining_cents": li.planned_cents - s})
    return {"id": b.id, "semester": b.semester, "status": b.status, "line_items": lines,
            "planned_cents": sum(x["planned_cents"] for x in lines),
            "spent_cents": sum(x["spent_cents"] for x in lines)}


class BudgetService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = BudgetRepository(db)

    def list(self, org_id: int) -> list[dict]:
        return [budget_view(self.repo, b) for b in self.repo.list(org_id)]

    def create(self, org_id: int, user_id: int, semester: str, items: list[dict], decisions: list[dict]) -> dict:
        semester = semester.strip()
        if not semester:
            raise HTTPException(422, "Pick a semester.")
        if self.repo.by_semester(org_id, semester):
            raise HTTPException(409, f"{semester} already has a budget. Open it instead.")
        if not items:
            raise HTTPException(422, "Add at least one line item.")
        # A new budget is "planned"; only the current semester's budget is "active", and that is the
        # one reimbursements are charged to.
        b = Budget(org_id=org_id, semester=semester, status="planned")
        for it in items:
            cat = (it.get("category") or "").strip()
            cents = it.get("planned_cents")
            if not cat:
                raise HTTPException(422, "Every line item needs a category.")
            if not isinstance(cents, int) or cents < 0:
                raise HTTPException(422, f'"{cat}" needs an amount of $0 or more.')
            b.line_items.append(LineItem(category=cat, planned_cents=cents))
        self.db.add(b)
        # record the treasurer's decision on each Planner Agent suggestion (FR-02, FR-14)
        arepo, drepo = AgentRepository(self.db), DecisionRepository(self.db)
        for d in decisions:
            s = arepo.suggestion(org_id, d.get("suggestion_id", 0))
            if s is None or s.status != "pending":
                continue
            s.status = d.get("decision", "accepted")
            drepo.record(org_id, f"Planner line: {s.content.get('category')} for {semester}", s.status, user_id,
                         d.get("reason"), s.id)
        self.db.commit()
        audit(self.db, user_id, "budget.create", f"{semester}, {len(items)} lines")
        return budget_view(self.repo, b)
