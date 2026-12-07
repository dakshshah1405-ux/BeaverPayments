"""Data access objects. Services call these instead of writing queries (architecture Fig. 3,
data access layer). Handbook search uses PostgreSQL full-text search on Postgres and a
simple keyword score on SQLite (development without Docker)."""
from __future__ import annotations

import re

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, selectinload

from .models import (SPENT_STATUSES, AgentSuggestion, AgentTask, Approval, Budget, DecisionLog, EventTag, Expense,
                     Flag, FundingRequest, HandbookSection, LineItem, Membership, PolicyRule, Receipt, Revenue, User)


class BudgetRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, org_id: int):
        return self.db.scalars(select(Budget).where(Budget.org_id == org_id)
                               .options(selectinload(Budget.line_items)).order_by(Budget.id.desc())).all()

    def get(self, org_id: int, budget_id: int) -> Budget | None:
        b = self.db.get(Budget, budget_id)
        return b if b and b.org_id == org_id else None

    def by_semester(self, org_id: int, semester: str) -> Budget | None:
        return self.db.scalar(select(Budget).where(Budget.org_id == org_id, Budget.semester == semester))

    def spent_by_line_item(self, budget_id: int) -> dict[int, int]:
        rows = self.db.execute(
            select(Expense.line_item_id, func.coalesce(func.sum(Expense.amount_cents), 0))
            .join(LineItem, LineItem.id == Expense.line_item_id)
            .where(LineItem.budget_id == budget_id, Expense.status.in_(SPENT_STATUSES))
            .group_by(Expense.line_item_id)).all()
        return {li: int(total) for li, total in rows}

    def line_item(self, org_id: int, line_item_id: int) -> LineItem | None:
        li = self.db.get(LineItem, line_item_id)
        return li if li and li.budget.org_id == org_id else None


class EventRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, org_id: int, include_archived: bool = False):
        stmt = select(EventTag).where(EventTag.org_id == org_id)
        if not include_archived:
            stmt = stmt.where(EventTag.active.is_(True))
        return self.db.scalars(stmt.order_by(EventTag.event_date.is_(None), EventTag.event_date, EventTag.name)).all()

    def get(self, org_id: int, event_id: int) -> EventTag | None:
        ev = self.db.get(EventTag, event_id)
        return ev if ev and ev.org_id == org_id else None

    def by_name(self, org_id: int, name: str) -> EventTag | None:
        return self.db.scalar(select(EventTag).where(EventTag.org_id == org_id,
                                                     func.lower(EventTag.name) == name.strip().lower()))

    def spent_by_event(self, org_id: int) -> dict[int | None, int]:
        """Approved or paid spending per event tag (None = General or a typed 'Other' name)."""
        rows = self.db.execute(
            select(Expense.event_id, func.coalesce(func.sum(Expense.amount_cents), 0))
            .where(Expense.org_id == org_id, Expense.status.in_(SPENT_STATUSES))
            .group_by(Expense.event_id)).all()
        return {ev: int(total) for ev, total in rows}

    def other_names(self, org_id: int) -> list[tuple[str, int, int]]:
        """Typed 'Other' event names not yet turned into tags: (name, count, total cents)."""
        rows = self.db.execute(
            select(Expense.event_other, func.count(), func.coalesce(func.sum(Expense.amount_cents), 0))
            .where(Expense.org_id == org_id, Expense.event_id.is_(None), Expense.event_other.is_not(None),
                   Expense.status != "rejected")
            .group_by(Expense.event_other).order_by(Expense.event_other)).all()
        return [(n, int(c), int(t)) for n, c, t in rows]


class RevenueRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, org_id: int):
        return self.db.scalars(select(Revenue).where(Revenue.org_id == org_id)
                               .options(selectinload(Revenue.event), selectinload(Revenue.recorder))
                               .order_by(Revenue.received_on.desc(), Revenue.id.desc())).all()

    def get(self, org_id: int, rid: int) -> Revenue | None:
        r = self.db.get(Revenue, rid)
        return r if r and r.org_id == org_id else None


class RequestRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, org_id: int):
        return self.db.scalars(select(FundingRequest).where(FundingRequest.org_id == org_id)
                               .options(selectinload(FundingRequest.items), selectinload(FundingRequest.flags))
                               .order_by(FundingRequest.id.desc())).all()

    def get(self, org_id: int, request_id: int) -> FundingRequest | None:
        r = self.db.get(FundingRequest, request_id)
        return r if r and r.org_id == org_id else None

    def find_by_name(self, org_id: int, name: str) -> FundingRequest | None:
        return self.db.scalar(select(FundingRequest).where(
            FundingRequest.org_id == org_id, func.lower(FundingRequest.event_name).contains(name.lower()))
            .order_by(FundingRequest.id.desc()))


class RuleRepository:
    def __init__(self, db: Session):
        self.db = db

    def active(self):
        return self.db.scalars(select(PolicyRule).where(PolicyRule.active.is_(True)).order_by(PolicyRule.id)).all()

    def by_code(self, code: str) -> PolicyRule | None:
        return self.db.scalar(select(PolicyRule).where(PolicyRule.code == code))


class HandbookRepository:
    def __init__(self, db: Session):
        self.db = db

    def by_ref(self, ref: str) -> HandbookSection | None:
        return self.db.scalar(select(HandbookSection).where(HandbookSection.ref == ref))

    def search(self, query: str, limit: int = 4):
        if self.db.bind.dialect.name == "postgresql":
            sql = text("""
                SELECT id FROM handbook_sections
                WHERE to_tsvector('english', title || ' ' || text) @@ websearch_to_tsquery('english', :q)
                ORDER BY ts_rank(to_tsvector('english', title || ' ' || text), websearch_to_tsquery('english', :q)) DESC
                LIMIT :n""")
            ids = [r[0] for r in self.db.execute(sql, {"q": query, "n": limit})]
            if ids:
                rows = {s.id: s for s in self.db.scalars(select(HandbookSection).where(HandbookSection.id.in_(ids)))}
                return [rows[i] for i in ids]
        # keyword score (SQLite, or no full-text hit)
        words = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 2]
        scored = []
        for s in self.db.scalars(select(HandbookSection)).all():
            hay = f"{s.title} {s.text}".lower()
            score = sum(hay.count(w) for w in words)
            if score:
                scored.append((score, s.id, s))
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [s for _, _, s in scored[:limit]]


class ExpenseRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, org_id: int, expense_id: int, lock: bool = False) -> Expense | None:
        stmt = select(Expense).where(Expense.id == expense_id, Expense.org_id == org_id)
        if lock and self.db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update()   # UC-04: two officers can't approve the same expense
        return self.db.scalar(stmt)

    def list(self, org_id: int, submitted_by: int | None = None, statuses: tuple[str, ...] | None = None,
             kind: str | None = None):
        stmt = select(Expense).where(Expense.org_id == org_id).options(
            selectinload(Expense.receipt), selectinload(Expense.approvals), selectinload(Expense.line_item),
            selectinload(Expense.event))
        if submitted_by is not None:
            stmt = stmt.where(Expense.submitted_by == submitted_by)
        if statuses:
            stmt = stmt.where(Expense.status.in_(statuses))
        if kind:
            stmt = stmt.where(Expense.kind == kind)
        return self.db.scalars(stmt.order_by(Expense.id.desc())).all()

    def duplicates_of(self, org_id: int, store: str | None, total_cents: int | None, purchase_date, exclude_id=None):
        if not store or total_cents is None:
            return []
        stmt = (select(Expense).join(Receipt, Receipt.expense_id == Expense.id)
                .where(Expense.org_id == org_id, func.lower(Receipt.store) == store.lower(),
                       Receipt.total_cents == total_cents, Expense.status != "rejected"))
        if purchase_date:
            stmt = stmt.where(Receipt.purchase_date == purchase_date)
        if exclude_id:
            stmt = stmt.where(Expense.id != exclude_id)
        return self.db.scalars(stmt).all()


class AgentRepository:
    def __init__(self, db: Session):
        self.db = db

    def suggestion(self, org_id: int, sid: int) -> AgentSuggestion | None:
        s = self.db.get(AgentSuggestion, sid)
        return s if s and s.task.org_id == org_id else None


class DecisionRepository:
    def __init__(self, db: Session):
        self.db = db

    def record(self, org_id: int, subject: str, decision: str, decided_by: int, reason: str | None = None,
               suggestion_id: int | None = None) -> DecisionLog:
        row = DecisionLog(org_id=org_id, subject=subject, decision=decision, reason=reason,
                          decided_by=decided_by, suggestion_id=suggestion_id)
        self.db.add(row)
        return row

    def list(self, org_id: int, limit: int = 200):
        return self.db.scalars(select(DecisionLog).where(DecisionLog.org_id == org_id)
                               .options(selectinload(DecisionLog.decider))
                               .order_by(DecisionLog.id.desc()).limit(limit)).all()


class MemberRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, org_id: int):
        return self.db.scalars(select(Membership).where(Membership.org_id == org_id)
                               .options(selectinload(Membership.user)).order_by(Membership.id)).all()

    def all_users_with_roles(self):
        return self.db.execute(select(User, Membership).join(Membership, Membership.user_id == User.id)
                               .order_by(User.id)).all()
