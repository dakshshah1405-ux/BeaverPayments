"""Reimbursements (UC-03) and approvals (UC-04)."""
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import audit as audit_agent
from ..agents import receipt as receipt_agent
from ..audit import audit
from ..models import Approval, AuditLog, Expense, Membership, Organization, Receipt
from ..repositories import AgentRepository, BudgetRepository, DecisionRepository, ExpenseRepository
from ..rules.engine import money
from .common import ALLOWED_TYPES, MAX_BYTES, Notifier, StorageClient


def expense_view(db: Session, e: Expense, with_flags: bool = False) -> dict:
    r = e.receipt
    d = {"id": e.id, "amount_cents": e.amount_cents, "description": e.description, "status": e.status,
         "over_budget": e.over_budget, "reject_reason": e.reject_reason, "created_at": e.created_at.isoformat(),
         "line_item": {"id": e.line_item.id, "category": e.line_item.category},
         "submitted_by": {"id": e.submitter.id, "name": e.submitter.name},
         "receipt": None if r is None else {"id": r.id, "store": r.store, "total_cents": r.total_cents,
                                            "purchase_date": r.purchase_date.isoformat() if r.purchase_date else None},
         "approvals": [{"by": a.approver.name, "role": a.role, "decision": a.decision, "reason": a.reason,
                        "at": a.at.isoformat()} for a in e.approvals]}
    if with_flags:
        d["audit_flags"] = audit_agent.expense_flags(db, e)
        sent = adviser_wait(e)
        if sent is not None:
            reminded = last_reminder(db, e.id)
            d["adviser_wait"] = {"days": (datetime.now(timezone.utc) - sent).days,
                                 "reminded_at": reminded.isoformat() if reminded else None}
    return d


ADVISER_REMIND_AFTER = timedelta(days=5)   # UC-04 exception 2


def adviser_wait(e: Expense) -> datetime | None:
    """When the treasurer sent this expense to the adviser (their approval), if it is still waiting."""
    if e.status != "waiting_adviser":
        return None
    sent = [a.at for a in e.approvals if a.role == "treasurer" and a.decision == "approved"]
    return sent[-1] if sent else None


def last_reminder(db: Session, expense_id: int) -> datetime | None:
    row = db.scalar(select(AuditLog).where(AuditLog.action == "notify",
                                           AuditLog.detail.like(f"%Reminder: expense #{expense_id} %"))
                    .order_by(AuditLog.id.desc()))
    return row.at if row else None


def _org_member(db: Session, org_id: int, role: str) -> Membership | None:
    return db.scalar(select(Membership).where(Membership.org_id == org_id, Membership.role == role,
                                              Membership.active.is_(True)))


class ReimburseService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ExpenseRepository(db)

    def upload_receipt(self, org_id: int, user_id: int, data: bytes, media_type: str) -> dict:
        if media_type not in ALLOWED_TYPES:
            raise HTTPException(415, "Upload a JPG, PNG, WEBP or GIF photo, or a PDF.")
        if not data or len(data) > MAX_BYTES:
            raise HTTPException(413, "The file must be between 1 byte and 10 MB.")
        key = StorageClient().put(data, media_type)
        rec = Receipt(uploaded_by=user_id, file_path=key, media_type=media_type)
        self.db.add(rec)
        self.db.flush()
        res = receipt_agent.run(self.db, rec, data, org_id, user_id)
        if res["fields"]:
            f = res["fields"]
            rec.store = f["store"]
            rec.purchase_date = date.fromisoformat(f["purchase_date"]) if f["purchase_date"] else None
            rec.total_cents = round(f["total"] * 100) if f["total"] is not None else None
        self.db.commit()
        return {"receipt_id": rec.id, **res}

    def submit(self, org_id: int, user_id: int, data: dict) -> dict:
        rec = self.db.get(Receipt, data.get("receipt_id") or 0)
        if rec is None or rec.uploaded_by != user_id or rec.expense_id is not None:
            raise HTTPException(422, "Attach a receipt first.")
        li = BudgetRepository(self.db).line_item(org_id, data.get("line_item_id") or 0)
        if li is None:
            raise HTTPException(422, "Pick a budget line item.")
        amount = data.get("amount_cents")
        if not isinstance(amount, int) or amount <= 0:
            raise HTTPException(422, "Enter the amount you paid.")
        store = (data.get("store") or "").strip() or None
        try:
            pdate = date.fromisoformat(data["purchase_date"]) if data.get("purchase_date") else None
        except ValueError:
            raise HTTPException(422, "Purchase date must be YYYY-MM-DD.")

        # member's decision on the Receipt Agent's suggestion (confirm or correct)
        sid = data.get("suggestion_id")
        if sid:
            s = AgentRepository(self.db).suggestion(org_id, sid)
            if s and s.status == "pending":
                same = (s.content.get("store") == store and s.content.get("purchase_date") == (pdate.isoformat() if pdate else None)
                        and s.content.get("total") is not None and round(s.content["total"] * 100) == amount)
                s.status = "accepted" if same else "edited"
                DecisionRepository(self.db).record(org_id, f"Receipt fields for {store or 'receipt'} {money(amount)}",
                                                   s.status, user_id, None, s.id)
        rec.store, rec.purchase_date, rec.total_cents, rec.confirmed = store, pdate, amount, True

        spent = BudgetRepository(self.db).spent_by_line_item(li.budget_id).get(li.id, 0)
        e = Expense(org_id=org_id, line_item_id=li.id, submitted_by=user_id, amount_cents=amount,
                    description=(data.get("description") or "").strip()[:300], status="pending",
                    over_budget=amount > li.planned_cents - spent)
        self.db.add(e)
        self.db.flush()
        rec.expense_id = e.id
        self.db.commit()
        treasurer = _org_member(self.db, org_id, "treasurer")
        if treasurer:
            Notifier(self.db).notify(user_id, treasurer.user_id, f"New reimbursement #{e.id} for {money(amount)}")
        audit(self.db, user_id, "expense.submit", f"#{e.id} {money(amount)} over_budget={e.over_budget}")
        self.db.refresh(e)
        return expense_view(self.db, e, with_flags=True)

    def mine(self, org_id: int, user_id: int) -> list[dict]:
        return [expense_view(self.db, e) for e in self.repo.list(org_id, submitted_by=user_id)]

    def all(self, org_id: int) -> list[dict]:
        return [expense_view(self.db, e) for e in self.repo.list(org_id)]

    def receipt_file(self, org_id: int, user_id: int, role: str, receipt_id: int) -> tuple[bytes, str]:
        rec = self.db.get(Receipt, receipt_id)
        if rec is None or rec.expense is None or rec.expense.org_id != org_id:
            raise HTTPException(404, "Receipt not found")
        if role == "member" and rec.uploaded_by != user_id:   # QA-PR-01: members see only their own
            audit(self.db, user_id, "receipt.view", f"denied receipt {receipt_id}", allowed=False)
            raise HTTPException(403, "You can only see your own receipts.")
        return StorageClient().get(rec.file_path), rec.media_type


class ApprovalService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ExpenseRepository(db)

    def remind_adviser_if_due(self, org_id: int) -> int:
        """UC-04 exception 2: if the adviser hasn't signed off after 5 days, remind them (at most once a
        day). There is no scheduler, so this runs whenever the approval queue is opened. Returns how many
        reminders were sent."""
        adviser = _org_member(self.db, org_id, "adviser")
        if adviser is None:
            return 0
        now, sent = datetime.now(timezone.utc), 0
        for e in self.repo.list(org_id, statuses=("waiting_adviser",)):
            start = adviser_wait(e)
            if start is None or now - start < ADVISER_REMIND_AFTER:
                continue
            last = last_reminder(self.db, e.id)
            if last is not None and now - last < timedelta(days=1):
                continue
            by = next(a.approver_id for a in reversed(e.approvals) if a.role == "treasurer")
            Notifier(self.db).notify(by, adviser.user_id, f"Reminder: expense #{e.id} ({money(e.amount_cents)}) "
                                                          f"has waited {(now - start).days} days for your sign-off")
            sent += 1
        return sent

    def queue(self, org_id: int, role: str) -> list[dict]:
        self.remind_adviser_if_due(org_id)
        statuses = ("waiting_adviser",) if role == "adviser" else ("pending", "waiting_adviser")
        return [expense_view(self.db, e, with_flags=True) for e in self.repo.list(org_id, statuses=statuses)]

    def decide(self, org_id: int, user_id: int, role: str, expense_id: int, decision: str, reason: str | None) -> dict:
        if decision not in ("approve", "reject"):
            raise HTTPException(422, "Decision must be approve or reject")
        e = self.repo.get(org_id, expense_id, lock=True)   # row lock on Postgres (UC-04 exc. 3)
        if e is None:
            raise HTTPException(404, "Expense not found")
        if e.submitted_by == user_id:
            raise HTTPException(403, "You can't approve or reject your own reimbursement.")
        if role == "adviser":
            if e.status != "waiting_adviser":
                raise HTTPException(409, f"This expense is {e.status.replace('_', ' ')}, not waiting for the adviser.")
        elif role == "treasurer":
            if e.status != "pending":
                raise HTTPException(409, f"This expense is already {e.status.replace('_', ' ')}.")
        else:
            raise HTTPException(403, "Only the treasurer or adviser can decide on expenses.")
        if decision == "reject" and not (reason or "").strip():
            raise HTTPException(422, "Give a reason for rejecting.")

        org = self.db.get(Organization, org_id)
        self.db.add(Approval(expense_id=e.id, approver_id=user_id, role=role,
                             decision="approved" if decision == "approve" else "rejected",
                             reason=(reason or "").strip() or None))
        notifier = Notifier(self.db)
        if decision == "reject":
            e.status, e.reject_reason = "rejected", reason.strip()
            msg = f"Reimbursement #{e.id} was rejected: {e.reject_reason}"
        elif role == "treasurer" and e.amount_cents > org.adviser_limit_cents:
            e.status = "waiting_adviser"
            msg = f"Reimbursement #{e.id} is waiting for adviser sign-off"
            adviser = _org_member(self.db, org_id, "adviser")
            if adviser:
                notifier.notify(user_id, adviser.user_id, f"Expense #{e.id} ({money(e.amount_cents)}) needs your sign-off")
        else:
            e.status = "approved"
            msg = f"Reimbursement #{e.id} was approved"
        DecisionRepository(self.db).record(org_id, f"Expense #{e.id} {money(e.amount_cents)}",
                                           "approved" if decision == "approve" else "rejected", user_id, reason)
        self.db.commit()
        notifier.notify(user_id, e.submitted_by, msg)
        audit(self.db, user_id, f"expense.{decision}", f"#{e.id} -> {e.status}")
        self.db.refresh(e)
        return expense_view(self.db, e, with_flags=True)
