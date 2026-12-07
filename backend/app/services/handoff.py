"""UC-05 Year-End Handoff (FR-12).

1. Treasurer starts the handoff; open items (pending reimbursements, approved expenses with no
   receipt) block it.
2. The Audit Agent drafts a summary; the treasurer edits and approves it (Decision Log).
3. The audit report is generated as PDF and CSV and saved.
4. The treasurer picks the incoming treasurer; that person accepts, gets the treasurer role, and
   the old treasurer becomes read-only (role "viewer").
If the incoming treasurer hasn't accepted after 7 days, a reminder is sent and the old treasurer
stays in charge."""
import csv
import io
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import audit as audit_agent
from ..audit import audit
from ..models import Budget, FundingRequest, Handoff, Membership, Organization
from ..repositories import AgentRepository, BudgetRepository, DecisionRepository, ExpenseRepository
from ..rules.engine import money
from .common import Notifier, StorageClient

REMIND_AFTER = timedelta(days=7)


def _aware(d: datetime | None) -> datetime | None:
    return d.replace(tzinfo=timezone.utc) if d is not None and d.tzinfo is None else d


def view(h: Handoff | None) -> dict | None:
    if h is None:
        return None
    return {"id": h.id, "status": h.status, "summary": h.summary,
            "from_user": {"id": h.from_user_id, "name": h.from_user.name},
            "to_user": {"id": h.to_user.id, "name": h.to_user.name} if h.to_user else None,
            "has_reports": bool(h.pdf_key and h.csv_key),
            "sent_at": h.sent_at.isoformat() if h.sent_at else None,
            "done_at": h.done_at.isoformat() if h.done_at else None}


class HandoffService:
    def __init__(self, db: Session, storage: StorageClient | None = None):
        self.db = db
        self.storage = storage or StorageClient()

    # ---------- reads
    def current(self, org_id: int) -> Handoff | None:
        return self.db.scalar(select(Handoff).where(Handoff.org_id == org_id,
                                                    Handoff.status.in_(("draft", "waiting_accept")))
                              .order_by(Handoff.id.desc()))

    def get(self, org_id: int, hid: int) -> Handoff:
        h = self.db.get(Handoff, hid)
        if h is None or h.org_id != org_id:
            raise HTTPException(404, "Handoff not found")
        return h

    def open_items(self, org_id: int) -> list[str]:
        items = []
        for e in ExpenseRepository(self.db).list(org_id, statuses=("pending", "waiting_adviser")):
            who = "waiting for the adviser" if e.status == "waiting_adviser" else "pending"
            kind = "Vendor bill" if e.kind == "vendor" else "Reimbursement"
            items.append(f"{kind} #{e.id} ({money(e.amount_cents)}, {e.event_label}) is {who}.")
        active = self.db.scalar(select(Budget).where(Budget.org_id == org_id, Budget.status == "active"))
        if active is not None:
            for e in ExpenseRepository(self.db).list(org_id, statuses=("approved", "paid")):
                if e.kind == "reimbursement" and e.line_item is not None and e.line_item.budget_id == active.id                         and e.receipt is None:
                    items.append(f"Approved expense #{e.id} ({money(e.amount_cents)}) has no receipt.")
        return items

    def status(self, org_id: int) -> dict:
        h = self.current(org_id)
        if h is not None:
            self.remind_if_due(h)
        return {"handoff": view(h), "open_items": self.open_items(org_id)}

    def incoming_for(self, org_id: int, user_id: int) -> dict | None:
        h = self.current(org_id)
        return view(h) if h and h.status == "waiting_accept" and h.to_user_id == user_id else None

    # ---------- facts for the summary and the report
    def facts(self, org_id: int) -> str:
        brepo = BudgetRepository(self.db)
        lines = []
        for b in brepo.list(org_id):
            spent = brepo.spent_by_line_item(b.id)
            planned_total = sum(li.planned_cents for li in b.line_items)
            spent_total = sum(spent.values())
            lines.append(f"{b.semester} ({b.status}): spent {money(spent_total)} of {money(planned_total)} planned.")
            for li in b.line_items:
                s = spent.get(li.id, 0)
                over = " (over budget)" if s > li.planned_cents else ""
                lines.append(f"  - {li.category}: {money(s)} of {money(li.planned_cents)}{over}")
        reqs = self.db.scalars(select(FundingRequest).where(FundingRequest.org_id == org_id)).all()
        for r in reqs:
            state = "ready to submit" if r.status == "ready" else "draft"
            lines.append(f"UPAC request '{r.event_name}' ({r.event_date.isoformat()}): {money(r.requested_cents)}, {state}.")
        rejected = ExpenseRepository(self.db).list(org_id, statuses=("rejected",))
        if rejected:
            lines.append(f"{len(rejected)} reimbursement(s) were rejected this year.")
        for i in audit_agent.find_issues(self.db, org_id):
            lines.append(f"Audit finding: {i['text']}")
        return "\n".join(lines)

    # ---------- steps
    def start(self, org_id: int, user_id: int) -> dict:
        if self.current(org_id) is not None:
            raise HTTPException(409, "A handoff is already in progress.")
        items = self.open_items(org_id)
        if items:
            audit(self.db, user_id, "handoff.blocked", f"{len(items)} open item(s)")
            raise HTTPException(409, {"message": "Resolve these open items before the handoff.", "open_items": items})
        draft = audit_agent.handoff_summary(self.db, org_id, user_id, self.facts(org_id))
        h = Handoff(org_id=org_id, from_user_id=user_id, summary=draft["text"], suggestion_id=draft["suggestion_id"])
        self.db.add(h)
        self.db.commit()
        audit(self.db, user_id, "handoff.start", f"handoff #{h.id}, summary by {draft['mode']}")
        return {"handoff": view(h), "mode": draft["mode"]}

    def approve(self, org_id: int, user_id: int, hid: int, summary: str, to_user_id: int) -> dict:
        h = self.get(org_id, hid)
        if h.status != "draft":
            raise HTTPException(409, "This handoff was already sent.")
        summary = summary.strip()
        if not summary:
            raise HTTPException(422, "The summary can't be empty.")
        incoming = self.db.scalar(select(Membership).where(Membership.org_id == org_id, Membership.user_id == to_user_id,
                                                           Membership.status == "active"))
        if incoming is None or to_user_id == user_id:
            raise HTTPException(422, "Pick an active member of the organization as the incoming treasurer.")
        if incoming.role == "adviser":
            raise HTTPException(422, "The adviser can't be the treasurer.")
        # Decision Log: was the Audit Agent's draft accepted as is or edited?
        s = AgentRepository(self.db).suggestion(org_id, h.suggestion_id) if h.suggestion_id else None
        decision = "accepted" if s is not None and s.content.get("text", "").strip() == summary else "edited"
        if s is not None:
            s.status = decision
        DecisionRepository(self.db).record(org_id, "Audit Agent: handoff summary", decision, user_id, None,
                                           h.suggestion_id)
        h.summary, h.to_user_id = summary, to_user_id
        h.pdf_key = self.storage.put(self.report_pdf(org_id, h), "application/pdf")
        h.csv_key = self.storage.put(self.report_csv(org_id), "text/csv")
        h.status, h.sent_at = "waiting_accept", datetime.now(timezone.utc)
        self.db.commit()
        Notifier(self.db).notify(user_id, to_user_id, "You were picked as the next treasurer. Open the dashboard to accept.")
        audit(self.db, user_id, "handoff.send", f"handoff #{h.id} to user {to_user_id}")
        return {"handoff": view(h)}

    def accept(self, org_id: int, user_id: int, hid: int) -> dict:
        h = self.get(org_id, hid)
        if h.status != "waiting_accept" or h.to_user_id != user_id:
            raise HTTPException(403, "This handoff isn't waiting for you.")
        new = self.db.scalar(select(Membership).where(Membership.org_id == org_id, Membership.user_id == user_id))
        old = self.db.scalar(select(Membership).where(Membership.org_id == org_id, Membership.user_id == h.from_user_id))
        new.role = "treasurer"
        if old is not None and old.role == "treasurer":
            old.role = "viewer"
        h.status, h.done_at = "done", datetime.now(timezone.utc)
        DecisionRepository(self.db).record(org_id, "Year-End Handoff: treasurer role", "accepted", user_id,
                                           f"{h.from_user.name} handed the treasurer role to {new.user.name}")
        self.db.commit()
        audit(self.db, user_id, "handoff.accept", f"handoff #{h.id}: {new.user.name} is now treasurer, "
                                                  f"{h.from_user.name} is read-only")
        return {"handoff": view(h)}

    def cancel(self, org_id: int, user_id: int, hid: int) -> dict:
        h = self.get(org_id, hid)
        if h.status not in ("draft", "waiting_accept"):
            raise HTTPException(409, "This handoff is finished.")
        h.status = "cancelled"
        self.db.commit()
        audit(self.db, user_id, "handoff.cancel", f"handoff #{h.id}")
        return {"handoff": view(h)}

    def remind_if_due(self, h: Handoff) -> None:
        """Exception 2: no answer after 7 days -> remind (once a day); the old treasurer stays in charge."""
        if h.status != "waiting_accept" or h.sent_at is None:
            return
        now = datetime.now(timezone.utc)
        last = _aware(h.reminded_at) or _aware(h.sent_at)
        if now - _aware(h.sent_at) >= REMIND_AFTER and (h.reminded_at is None or now - last >= timedelta(days=1)):
            Notifier(self.db).notify(h.from_user_id, h.to_user_id, "Reminder: please accept the treasurer role.")
            h.reminded_at = now
            self.db.commit()

    def report(self, org_id: int, hid: int, kind: str) -> tuple[bytes, str, str]:
        h = self.get(org_id, hid)
        key = h.pdf_key if kind == "pdf" else h.csv_key
        if not key:
            raise HTTPException(409, "The report is created when the summary is approved.")
        mt = "application/pdf" if kind == "pdf" else "text/csv"
        return self.storage.get(key), mt, f"audit_report_{h.id}.{kind}"

    # ---------- report files
    def report_csv(self, org_id: int) -> bytes:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["expense_id", "kind", "event", "semester", "line_item", "description", "amount", "status", "submitted_by",
                    "store", "purchase_date", "decided_by", "created_at"])
        for e in sorted(ExpenseRepository(self.db).list(org_id), key=lambda x: x.id):
            r = e.receipt
            decided = "; ".join(f"{a.decision} by {a.approver.name}" for a in e.approvals)
            li = e.line_item
            w.writerow([e.id, e.kind, e.event_label, li.budget.semester if li else "", li.category if li else "", e.description,
                        f"{e.amount_cents / 100:.2f}", e.status, e.submitter.name, r.store if r else "",
                        r.purchase_date.isoformat() if r and r.purchase_date else "", decided,
                        e.created_at.date().isoformat()])
        return buf.getvalue().encode("utf-8")

    def report_pdf(self, org_id: int, h: Handoff) -> bytes:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        org = self.db.get(Organization, org_id)
        st = getSampleStyleSheet()
        out = io.BytesIO()
        doc = SimpleDocTemplate(out, pagesize=letter, title="Audit report")
        parts = [Paragraph(f"Audit report: {org.name}", st["Title"]),
                 Paragraph(f"Prepared by {h.from_user.name}, {datetime.now().strftime('%m/%d/%Y')}", st["Normal"]),
                 Spacer(1, 12), Paragraph("Handoff summary", st["Heading2"])]
        for line in h.summary.splitlines():
            if line.strip():
                parts.append(Paragraph(line.replace("&", "&amp;").replace("<", "&lt;"), st["Normal"]))
        brepo = BudgetRepository(self.db)
        for b in brepo.list(org_id):
            spent = brepo.spent_by_line_item(b.id)
            rows = [["Line item", "Planned", "Spent", "Remaining"]]
            for li in b.line_items:
                s = spent.get(li.id, 0)
                rows.append([li.category, money(li.planned_cents), money(s), money(li.planned_cents - s)])
            t = Table(rows, colWidths=[180, 100, 100, 100])
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14213D")),
                                   ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]))
            parts += [Spacer(1, 12), Paragraph(f"{b.semester} ({b.status})", st["Heading3"]), t]
        exp = ExpenseRepository(self.db).list(org_id)
        parts += [Spacer(1, 12), Paragraph(f"Expenses: {len(exp)} total, "
                                           f"{sum(e.status == 'approved' for e in exp)} approved, "
                                           f"{sum(e.status == 'rejected' for e in exp)} rejected. "
                                           "Every expense is listed in the CSV file.", st["Normal"])]
        doc.build(parts)
        return out.getvalue()
