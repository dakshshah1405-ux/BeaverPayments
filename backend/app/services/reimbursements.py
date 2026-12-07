"""Money going out: reimbursements (UC-03), vendor bills, approvals (UC-04) and marking them paid.

Every expense is tagged with an event (or General, or a typed "Other" name) so it shows up on that
event's income and spending sheet, and records whether UPAC or the club's own money pays for it."""
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import audit as audit_agent
from ..agents import receipt as receipt_agent
from ..audit import audit
from ..models import FUNDING_SOURCES, Approval, AuditLog, Expense, Membership, Organization, Receipt
from ..repositories import (AgentRepository, BudgetRepository, DecisionRepository, EventRepository,
                            ExpenseRepository)
from ..rules.engine import money
from .common import ALLOWED_TYPES, MAX_BYTES, Notifier, StorageClient

KIND_LABEL = {"reimbursement": "Reimbursement", "vendor": "Vendor bill"}
PAID_FROM_LABEL = {"asa": "the ASA account", "bank": "the bank account", "upac": "UPAC"}


def expense_view(db: Session, e: Expense, with_flags: bool = False) -> dict:
    r, li, ev = e.receipt, e.line_item, e.event
    d = {"id": e.id, "kind": e.kind, "amount_cents": e.amount_cents, "description": e.description,
         "status": e.status, "over_budget": e.over_budget, "reject_reason": e.reject_reason,
         "created_at": e.created_at.isoformat(),
         "line_item": None if li is None else {"id": li.id, "category": li.category},
         "event": None if ev is None else {"id": ev.id, "name": ev.name},
         "event_other": e.event_other, "event_label": e.event_label,
         "funding_source": e.funding_source, "payee_name": e.payee_name,
         "due_date": e.due_date.isoformat() if e.due_date else None,
         "paid_at": e.paid_at.isoformat() if e.paid_at else None, "paid_from": e.paid_from,
         "payment_ref": e.payment_ref, "paid_by": e.payer.name if e.payer else None,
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
    sent = [a.at for a in e.approvals if a.role in ("treasurer", "officer") and a.decision == "approved"]
    return sent[-1] if sent else None


def last_reminder(db: Session, expense_id: int) -> datetime | None:
    row = db.scalar(select(AuditLog).where(AuditLog.action == "notify",
                                           AuditLog.detail.like(f"%Reminder: expense #{expense_id} %"))
                    .order_by(AuditLog.id.desc()))
    return row.at if row else None


def _org_member(db: Session, org_id: int, role: str) -> Membership | None:
    return db.scalar(select(Membership).where(Membership.org_id == org_id, Membership.role == role,
                                              Membership.active.is_(True)))


def _is_treasurer(db: Session, org_id: int, user_id: int) -> bool:
    t = _org_member(db, org_id, "treasurer")
    return t is not None and t.user_id == user_id


def _parse_date(value, label: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise HTTPException(422, f"{label} must be YYYY-MM-DD.")


def resolve_event(db: Session, org_id: int, data: dict) -> tuple[int | None, str | None]:
    """event_id picks a tag; event_other is a typed name (matched to a tag when it already exists);
    neither means General."""
    repo = EventRepository(db)
    if data.get("event_id"):
        ev = repo.get(org_id, data["event_id"])
        if ev is None or not ev.active:
            raise HTTPException(422, "Pick an event from the list.")
        return ev.id, None
    other = " ".join((data.get("event_other") or "").split())[:120]
    if other:
        ev = repo.by_name(org_id, other)
        if ev is not None and ev.active:
            return ev.id, None
        return None, other
    return None, None


def _funding(data: dict) -> str:
    src = data.get("funding_source") or "club"
    if src not in FUNDING_SOURCES:
        raise HTTPException(422, "Funding source must be club or upac.")
    return src


def _over_budget(db: Session, org_id: int, e: Expense) -> bool:
    """Over the budget line or the event's own budget, counting what is already approved or paid."""
    over = False
    if e.line_item is not None:
        li = e.line_item
        spent = BudgetRepository(db).spent_by_line_item(li.budget_id).get(li.id, 0)
        over = e.amount_cents > li.planned_cents - spent
    if e.event is not None and e.event.planned_cents is not None:
        spent = EventRepository(db).spent_by_event(org_id).get(e.event.id, 0)
        over = over or e.amount_cents > e.event.planned_cents - spent
    return over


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

    def _line_item(self, org_id: int, line_item_id):
        if not line_item_id:
            return None
        li = BudgetRepository(self.db).line_item(org_id, line_item_id)
        if li is None:
            raise HTTPException(422, "That budget line doesn't exist.")
        return li

    def submit(self, org_id: int, user_id: int, data: dict) -> dict:
        rec = self.db.get(Receipt, data.get("receipt_id") or 0)
        if rec is None or rec.uploaded_by != user_id or rec.expense_id is not None:
            raise HTTPException(422, "Attach a receipt first.")
        li = self._line_item(org_id, data.get("line_item_id"))
        event_id, event_other = resolve_event(self.db, org_id, data)
        funding = _funding(data)
        amount = data.get("amount_cents")
        if not isinstance(amount, int) or amount <= 0:
            raise HTTPException(422, "Enter the amount you paid.")
        store = (data.get("store") or "").strip() or None
        pdate = _parse_date(data.get("purchase_date"), "Purchase date")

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

        e = Expense(org_id=org_id, kind="reimbursement", line_item_id=li.id if li else None, event_id=event_id,
                    event_other=event_other, funding_source=funding, submitted_by=user_id, amount_cents=amount,
                    description=(data.get("description") or "").strip()[:300], status="pending")
        self.db.add(e)
        self.db.flush()
        e.payee_name = e.submitter.name
        e.over_budget = _over_budget(self.db, org_id, e)
        rec.expense_id = e.id
        self.db.commit()
        treasurer = _org_member(self.db, org_id, "treasurer")
        if treasurer and treasurer.user_id != user_id:
            Notifier(self.db).notify(user_id, treasurer.user_id,
                                     f"New reimbursement #{e.id} for {money(amount)} ({e.event_label})")
        audit(self.db, user_id, "expense.submit", f"#{e.id} {money(amount)} event={e.event_label} over_budget={e.over_budget}")
        self.db.refresh(e)
        return expense_view(self.db, e, with_flags=True)

    def submit_vendor_bill(self, org_id: int, user_id: int, data: dict) -> dict:
        payee = " ".join((data.get("payee_name") or "").split())[:200]
        if not payee:
            raise HTTPException(422, "Enter the vendor's name.")
        amount = data.get("amount_cents")
        if not isinstance(amount, int) or amount <= 0:
            raise HTTPException(422, "Enter the amount owed.")
        rec = None
        if data.get("receipt_id"):
            rec = self.db.get(Receipt, data["receipt_id"])
            if rec is None or rec.uploaded_by != user_id or rec.expense_id is not None:
                raise HTTPException(422, "That invoice upload can't be used.")
        li = self._line_item(org_id, data.get("line_item_id"))
        event_id, event_other = resolve_event(self.db, org_id, data)
        e = Expense(org_id=org_id, kind="vendor", line_item_id=li.id if li else None, event_id=event_id,
                    event_other=event_other, funding_source=_funding(data), payee_name=payee,
                    due_date=_parse_date(data.get("due_date"), "Due date"), submitted_by=user_id,
                    amount_cents=amount, description=(data.get("description") or "").strip()[:300], status="pending")
        self.db.add(e)
        self.db.flush()
        e.over_budget = _over_budget(self.db, org_id, e)
        if rec is not None:
            rec.expense_id, rec.store, rec.total_cents, rec.confirmed = e.id, rec.store or payee, amount, True
        self.db.commit()
        treasurer = _org_member(self.db, org_id, "treasurer")
        if treasurer and treasurer.user_id != user_id:
            Notifier(self.db).notify(user_id, treasurer.user_id,
                                     f"New vendor bill #{e.id}: {payee} {money(amount)} ({e.event_label})")
        audit(self.db, user_id, "vendor.submit", f"#{e.id} {payee} {money(amount)} event={e.event_label}")
        self.db.refresh(e)
        return expense_view(self.db, e, with_flags=True)

    def update(self, org_id: int, user_id: int, expense_id: int, data: dict) -> dict:
        """Treasurer corrects the event, funding source, budget line or vendor details before paying."""
        e = self.repo.get(org_id, expense_id)
        if e is None:
            raise HTTPException(404, "Expense not found")
        if e.status in ("paid", "rejected"):
            raise HTTPException(409, f"This is already {e.status}; it can't be changed.")
        before = f"{e.event_label}, {e.funding_source}, line={e.line_item.category if e.line_item else '-'}"
        if "event_id" in data or "event_other" in data:
            e.event_id, e.event_other = resolve_event(self.db, org_id, data)
        if "funding_source" in data:
            e.funding_source = _funding(data)
        if "line_item_id" in data:
            li = self._line_item(org_id, data.get("line_item_id"))
            e.line_item_id = li.id if li else None
        if e.kind == "vendor":
            if data.get("payee_name"):
                e.payee_name = " ".join(data["payee_name"].split())[:200]
            if "due_date" in data:
                e.due_date = _parse_date(data.get("due_date"), "Due date")
        if "description" in data:
            e.description = (data.get("description") or "").strip()[:300]
        self.db.flush()
        self.db.expire(e, ["event", "line_item"])
        e.over_budget = _over_budget(self.db, org_id, e)
        after = f"{e.event_label}, {e.funding_source}, line={e.line_item.category if e.line_item else '-'}"
        if after != before:
            DecisionRepository(self.db).record(org_id, f"Expense #{e.id} details", "edited", user_id,
                                               f"{before} -> {after}")
        self.db.commit()
        audit(self.db, user_id, "expense.update", f"#{e.id} {after}")
        self.db.refresh(e)
        return expense_view(self.db, e, with_flags=True)

    def mine(self, org_id: int, user_id: int) -> list[dict]:
        return [expense_view(self.db, e) for e in self.repo.list(org_id, submitted_by=user_id, kind="reimbursement")]

    def all(self, org_id: int, kind: str | None = "reimbursement") -> list[dict]:
        return [expense_view(self.db, e) for e in self.repo.list(org_id, kind=kind)]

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
            by = next(a.approver_id for a in reversed(e.approvals) if a.decision == "approved")
            Notifier(self.db).notify(by, adviser.user_id, f"Reminder: expense #{e.id} ({money(e.amount_cents)}) "
                                                          f"has waited {(now - start).days} days for your sign-off")
            sent += 1
        return sent

    def queue(self, org_id: int, user_id: int, role: str) -> list[dict]:
        """What this person can decide on now. Officers only see the treasurer's own reimbursements,
        which the treasurer can't approve themselves."""
        self.remind_adviser_if_due(org_id)
        if role == "adviser":
            rows = self.repo.list(org_id, statuses=("waiting_adviser",))
        elif role == "officer":
            rows = [e for e in self.repo.list(org_id, statuses=("pending",), kind="reimbursement")
                    if _is_treasurer(self.db, org_id, e.submitted_by)]
        else:
            rows = self.repo.list(org_id, statuses=("pending", "waiting_adviser"))
        return [expense_view(self.db, e, with_flags=True) for e in rows]

    def to_pay(self, org_id: int) -> list[dict]:
        return [expense_view(self.db, e) for e in self.repo.list(org_id, statuses=("approved",))]

    def decide(self, org_id: int, user_id: int, role: str, expense_id: int, decision: str, reason: str | None) -> dict:
        if decision not in ("approve", "reject"):
            raise HTTPException(422, "Decision must be approve or reject")
        e = self.repo.get(org_id, expense_id, lock=True)   # row lock on Postgres (UC-04 exc. 3)
        if e is None:
            raise HTTPException(404, "Expense not found")
        # Nobody approves money paid back to themselves. A vendor bill pays the vendor, so whoever
        # entered it may still approve it.
        if e.kind == "reimbursement" and e.submitted_by == user_id:
            raise HTTPException(403, "You can't approve or reject your own reimbursement.")
        if role == "adviser":
            if e.status != "waiting_adviser":
                raise HTTPException(409, f"This expense is {e.status.replace('_', ' ')}, not waiting for the adviser.")
        elif role == "treasurer":
            if e.status != "pending":
                raise HTTPException(409, f"This expense is already {e.status.replace('_', ' ')}.")
        elif role == "officer":
            if e.kind != "reimbursement" or not _is_treasurer(self.db, org_id, e.submitted_by):
                raise HTTPException(403, "Officers only decide on the treasurer's own reimbursements.")
            if e.status != "pending":
                raise HTTPException(409, f"This expense is already {e.status.replace('_', ' ')}.")
        else:
            raise HTTPException(403, "Only the treasurer or adviser can decide on expenses.")
        if decision == "reject" and not (reason or "").strip():
            raise HTTPException(422, "Give a reason for rejecting.")

        org = self.db.get(Organization, org_id)
        label = KIND_LABEL[e.kind]
        self.db.add(Approval(expense_id=e.id, approver_id=user_id, role=role,
                             decision="approved" if decision == "approve" else "rejected",
                             reason=(reason or "").strip() or None))
        notifier = Notifier(self.db)
        if decision == "reject":
            e.status, e.reject_reason = "rejected", reason.strip()
            msg = f"{label} #{e.id} was rejected: {e.reject_reason}"
        elif role != "adviser" and org.require_adviser_signoff and e.amount_cents > org.adviser_limit_cents:
            e.status = "waiting_adviser"
            msg = f"{label} #{e.id} is waiting for adviser sign-off"
            adviser = _org_member(self.db, org_id, "adviser")
            if adviser:
                notifier.notify(user_id, adviser.user_id, f"Expense #{e.id} ({money(e.amount_cents)}) needs your sign-off")
        else:
            e.status = "approved"
            msg = f"{label} #{e.id} was approved"
        DecisionRepository(self.db).record(org_id, f"{label} #{e.id} {money(e.amount_cents)} ({e.event_label})",
                                           "approved" if decision == "approve" else "rejected", user_id, reason)
        self.db.commit()
        if e.submitted_by != user_id:
            notifier.notify(user_id, e.submitted_by, msg)
        audit(self.db, user_id, f"expense.{decision}", f"#{e.id} -> {e.status}")
        self.db.refresh(e)
        return expense_view(self.db, e, with_flags=True)

    def pay(self, org_id: int, user_id: int, expense_id: int, data: dict) -> dict:
        """Record that the money went out. UPAC-funded items are paid by UPAC; club-funded ones come out
        of the ASA account or straight from the bank account."""
        e = self.repo.get(org_id, expense_id, lock=True)
        if e is None:
            raise HTTPException(404, "Expense not found")
        if e.status != "approved":
            raise HTTPException(409, f"Only approved items can be marked paid; this one is {e.status.replace('_', ' ')}.")
        paid_from = "upac" if e.funding_source == "upac" else data.get("paid_from")
        if paid_from not in ("asa", "bank", "upac") or (paid_from == "upac" and e.funding_source != "upac"):
            raise HTTPException(422, "Say where the money came from: the ASA account or the bank account.")
        paid_on = _parse_date(data.get("paid_at"), "Payment date") or date.today()
        e.status, e.paid_at, e.paid_by, e.paid_from = "paid", paid_on, user_id, paid_from
        e.payment_ref = (data.get("payment_ref") or "").strip()[:200] or None
        label = KIND_LABEL[e.kind]
        # Name vendors, not people: the decision log is shown to the AI Assistant (QA-PR-01).
        to = f" to {e.payee_name}" if e.kind == "vendor" else ""
        DecisionRepository(self.db).record(org_id, f"{label} #{e.id} {money(e.amount_cents)} ({e.event_label}){to}",
                                           "paid", user_id, f"from {PAID_FROM_LABEL[paid_from]}"
                                           + (f", ref {e.payment_ref}" if e.payment_ref else ""))
        self.db.commit()
        if e.kind == "reimbursement" and e.submitted_by != user_id:
            Notifier(self.db).notify(user_id, e.submitted_by,
                                     f"Reimbursement #{e.id} ({money(e.amount_cents)}) was paid from {PAID_FROM_LABEL[paid_from]}")
        audit(self.db, user_id, "expense.pay", f"#{e.id} from {paid_from}")
        self.db.refresh(e)
        return expense_view(self.db, e)
