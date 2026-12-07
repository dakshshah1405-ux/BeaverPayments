"""Revenue, per-event income and spending sheets, and the full ledger (with CSV export).

Totals only count spending that was approved or paid. "Net to club" is revenue minus what the
club's own money paid for; UPAC-funded spending is shown separately because UPAC pays it."""
import csv
import io
from datetime import date

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..audit import audit
from ..models import REVENUE_SOURCES, SPENT_STATUSES, Expense, FundingRequest, Revenue
from ..repositories import DecisionRepository, EventRepository, ExpenseRepository, RevenueRepository
from ..rules.engine import money
from .events import event_view

PENDING = ("pending", "waiting_adviser")


def revenue_view(r: Revenue) -> dict:
    return {"id": r.id, "event": None if r.event is None else {"id": r.event.id, "name": r.event.name},
            "event_label": r.event.name if r.event else "General", "source": r.source,
            "description": r.description, "amount_cents": r.amount_cents, "received_on": r.received_on.isoformat(),
            "deposited_to": r.deposited_to, "recorded_by": r.recorder.name}


def _expense_line(e: Expense) -> dict:
    return {"id": e.id, "kind": e.kind, "date": _expense_date(e).isoformat(), "payee": e.payee_name or e.submitter.name,
            "description": e.description, "amount_cents": e.amount_cents, "status": e.status,
            "funding_source": e.funding_source, "paid_from": e.paid_from, "event_label": e.event_label,
            "line_item": e.line_item.category if e.line_item else None}


def _expense_date(e: Expense) -> date:
    if e.paid_at:
        return e.paid_at
    if e.receipt is not None and e.receipt.purchase_date:
        return e.receipt.purchase_date
    return e.created_at.date()


def totals(expenses: list[Expense], revenue: list[Revenue]) -> dict:
    counted = [e for e in expenses if e.status in SPENT_STATUSES]
    club = [e for e in counted if e.funding_source == "club"]
    rev = sum(r.amount_cents for r in revenue)
    club_cost = sum(e.amount_cents for e in club)
    return {
        "revenue_cents": rev,
        "revenue_asa_cents": sum(r.amount_cents for r in revenue if r.deposited_to == "asa"),
        "revenue_bank_cents": sum(r.amount_cents for r in revenue if r.deposited_to == "bank"),
        "cost_cents": sum(e.amount_cents for e in counted),
        "upac_cents": sum(e.amount_cents for e in counted if e.funding_source == "upac"),
        "club_cents": club_cost,
        "club_asa_cents": sum(e.amount_cents for e in club if e.paid_from == "asa"),
        "club_bank_cents": sum(e.amount_cents for e in club if e.paid_from == "bank"),
        "club_unpaid_cents": sum(e.amount_cents for e in club if e.status == "approved"),
        "pending_cents": sum(e.amount_cents for e in expenses if e.status in PENDING),
        "net_cents": rev - club_cost,
    }


class RevenueService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = RevenueRepository(db)

    def list(self, org_id: int) -> list[dict]:
        return [revenue_view(r) for r in self.repo.list(org_id)]

    def _apply(self, org_id: int, r: Revenue, data: dict) -> None:
        if "event_id" in data:
            if data.get("event_id"):
                ev = EventRepository(self.db).get(org_id, data["event_id"])
                if ev is None:
                    raise HTTPException(422, "Pick an event from the list.")
                r.event_id = ev.id
            else:
                r.event_id = None
        if "amount_cents" in data:
            a = data["amount_cents"]
            if not isinstance(a, int) or a <= 0:
                raise HTTPException(422, "Enter the amount received.")
            r.amount_cents = a
        if "source" in data:
            if data["source"] not in REVENUE_SOURCES:
                raise HTTPException(422, f"Source must be one of: {', '.join(REVENUE_SOURCES)}.")
            r.source = data["source"]
        if "deposited_to" in data:
            if data["deposited_to"] not in ("asa", "bank"):
                raise HTTPException(422, "Say where it was deposited: the ASA account or the bank account.")
            r.deposited_to = data["deposited_to"]
        if "received_on" in data:
            try:
                r.received_on = date.fromisoformat(data["received_on"]) if data.get("received_on") else date.today()
            except ValueError:
                raise HTTPException(422, "Date received must be YYYY-MM-DD.")
        if "description" in data:
            r.description = (data.get("description") or "").strip()[:300]

    def create(self, org_id: int, user_id: int, data: dict) -> dict:
        if not data.get("amount_cents"):
            raise HTTPException(422, "Enter the amount received.")
        r = Revenue(org_id=org_id, recorded_by=user_id, received_on=date.today(), source="other", deposited_to="asa")
        self._apply(org_id, r, data)
        self.db.add(r)
        self.db.commit()
        audit(self.db, user_id, "revenue.create", f"#{r.id} {money(r.amount_cents)} {r.source}")
        self.db.refresh(r)
        return revenue_view(r)

    def update(self, org_id: int, user_id: int, rid: int, data: dict) -> dict:
        r = self.repo.get(org_id, rid)
        if r is None:
            raise HTTPException(404, "Revenue entry not found")
        self._apply(org_id, r, data)
        self.db.commit()
        audit(self.db, user_id, "revenue.update", f"#{r.id} {money(r.amount_cents)}")
        self.db.refresh(r)
        return revenue_view(r)

    def delete(self, org_id: int, user_id: int, rid: int) -> dict:
        r = self.repo.get(org_id, rid)
        if r is None:
            raise HTTPException(404, "Revenue entry not found")
        DecisionRepository(self.db).record(org_id, f"Revenue #{r.id} {money(r.amount_cents)} ({r.source})",
                                           "deleted", user_id)
        self.db.delete(r)
        self.db.commit()
        audit(self.db, user_id, "revenue.delete", f"#{rid}")
        return {"deleted": rid}


class LedgerService:
    def __init__(self, db: Session):
        self.db = db

    def _expenses(self, org_id: int) -> list[Expense]:
        return [e for e in ExpenseRepository(self.db).list(org_id) if e.status != "rejected"]

    def sheet(self, org_id: int, event_id: int | None = None, other: str | None = None) -> dict:
        """One event's income and spending. No event_id and no other name means General."""
        ev = None
        if event_id is not None:
            ev = EventRepository(self.db).get(org_id, event_id)
            if ev is None:
                raise HTTPException(404, "Event not found")
        exps = [e for e in self._expenses(org_id)
                if (e.event_id == event_id if ev else e.event_id is None and (e.event_other or None) == (other or None))]
        revs = [r for r in RevenueRepository(self.db).list(org_id)
                if (r.event_id == event_id if ev else r.event_id is None and not other)]
        reqs = []
        if ev is not None:
            reqs = [{"id": q.id, "event_name": q.event_name, "status": q.status, "requested_cents": q.requested_cents}
                    for q in self.db.scalars(select(FundingRequest).where(FundingRequest.org_id == org_id,
                                                                          FundingRequest.event_id == ev.id)
                                             .options(selectinload(FundingRequest.items)))]
        label = ev.name if ev else (f"Other: {other}" if other else "General")
        return {"event": event_view(ev) if ev else None, "label": label, "other": other,
                "planned_cents": ev.planned_cents if ev else None,
                "spending": [_expense_line(e) for e in sorted(exps, key=_expense_date)],
                "revenue": [revenue_view(r) for r in sorted(revs, key=lambda r: r.received_on)],
                "upac_requests": reqs, "totals": totals(exps, revs)}

    def summary(self, org_id: int) -> list[dict]:
        """One row per event, then General and each typed "Other" name."""
        exps, revs = self._expenses(org_id), RevenueRepository(self.db).list(org_id)
        rows = []
        for ev in EventRepository(self.db).list(org_id, include_archived=True):
            e_ = [e for e in exps if e.event_id == ev.id]
            r_ = [r for r in revs if r.event_id == ev.id]
            if not ev.active and not e_ and not r_:
                continue
            rows.append({"key": f"event:{ev.id}", "event_id": ev.id, "label": ev.name, "kind": ev.kind,
                         "event_date": ev.event_date.isoformat() if ev.event_date else None, "active": ev.active,
                         "planned_cents": ev.planned_cents, **totals(e_, r_)})
        rows.append({"key": "general", "event_id": None, "label": "General", "kind": "general", "event_date": None,
                     "active": True, "planned_cents": None,
                     **totals([e for e in exps if e.event_id is None and not e.event_other],
                              [r for r in revs if r.event_id is None])})
        for name in sorted({e.event_other for e in exps if e.event_id is None and e.event_other}):
            rows.append({"key": f"other:{name}", "event_id": None, "other": name, "label": f"Other: {name}",
                         "kind": "other", "event_date": None, "active": True, "planned_cents": None,
                         **totals([e for e in exps if e.event_id is None and e.event_other == name], [])})
        return rows

    def ledger(self, org_id: int, f: dict) -> list[dict]:
        """Every transaction, newest first. Money out is negative, money in is positive."""
        rows = []
        if f.get("kind") in (None, "", "reimbursement", "vendor"):
            for e in ExpenseRepository(self.db).list(org_id):
                rows.append({"type": e.kind, "id": e.id, "date": _expense_date(e).isoformat(),
                             "event_id": e.event_id, "event_label": e.event_label,
                             "party": e.payee_name or e.submitter.name, "description": e.description,
                             "amount_cents": -e.amount_cents, "funding_source": e.funding_source,
                             "account": e.paid_from, "status": e.status,
                             "line_item": e.line_item.category if e.line_item else None,
                             "reference": e.payment_ref, "submitted_by": e.submitter.name})
        if f.get("kind") in (None, "", "revenue"):
            for r in RevenueRepository(self.db).list(org_id):
                rows.append({"type": "revenue", "id": r.id, "date": r.received_on.isoformat(), "event_id": r.event_id,
                             "event_label": r.event.name if r.event else "General", "party": r.source,
                             "description": r.description, "amount_cents": r.amount_cents, "funding_source": "club",
                             "account": r.deposited_to, "status": "received", "line_item": None, "reference": None,
                             "submitted_by": r.recorder.name})

        def keep(row) -> bool:
            if f.get("kind") and row["type"] != f["kind"]:
                return False
            if f.get("event") == "general" and (row["event_id"] is not None or row["event_label"] != "General"):
                return False
            if f.get("event") not in (None, "", "general") and str(row["event_id"]) != str(f["event"]):
                return False
            if f.get("funding_source") and row["funding_source"] != f["funding_source"]:
                return False
            if f.get("account") and row["account"] != f["account"]:
                return False
            if f.get("status") and row["status"] != f["status"]:
                return False
            if f.get("date_from") and row["date"] < f["date_from"]:
                return False
            if f.get("date_to") and row["date"] > f["date_to"]:
                return False
            return True

        rows = [r for r in rows if keep(r)]
        rows.sort(key=lambda r: (r["date"], r["type"], r["id"]), reverse=True)
        return rows

    def ledger_csv(self, org_id: int, f: dict) -> bytes:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["date", "type", "id", "event", "payee_or_source", "description", "amount", "funding",
                    "account", "status", "budget_line", "reference", "entered_by"])
        for r in self.ledger(org_id, f):
            w.writerow([r["date"], r["type"], r["id"], r["event_label"], r["party"], r["description"],
                        f"{r['amount_cents'] / 100:.2f}", r["funding_source"], r["account"] or "", r["status"],
                        r["line_item"] or "", r["reference"] or "", r["submitted_by"]])
        return buf.getvalue().encode("utf-8")
