"""Funding requests (UC-02): create/edit, validate with the Compliance Agent, resolve flags,
and export the PDF packet once nothing is open (FR-04 to FR-07)."""
from __future__ import annotations

import io
from datetime import date, datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import Flag, FundingRequest, RequestItem
from ..repositories import AgentRepository, DecisionRepository, RequestRepository
from ..rules.engine import money

CATEGORIES = ["food", "performer", "venue", "equipment", "advertising", "enhancement", "travel", "other"]


def flag_view(f: Flag) -> dict:
    return {"id": f.id, "kind": f.kind, "source": f.source, "status": f.status, "message": f.message,
            "rule_code": f.rule.code if f.rule else None, "rule_title": f.rule.title if f.rule else None,
            "handbook_ref": f.handbook_ref, "item_id": f.item_id, "reason": f.reason}


def request_view(r: FundingRequest) -> dict:
    return {
        "id": r.id, "event_name": r.event_name, "event_date": r.event_date.isoformat(),
        "expected_attendance": r.expected_attendance, "open_to_all_students": r.open_to_all_students,
        "total_program_cost_cents": r.total_program_cost_cents, "asa_balance_cents": r.asa_balance_cents,
        "budget_id": r.budget_id, "event_id": r.event_id, "status": r.status, "requested_cents": r.requested_cents,
        "validated_at": r.validated_at.isoformat() if r.validated_at else None,
        "items": [{"id": i.id, "category": i.category, "description": i.description, "vendor": i.vendor,
                   "amount_cents": i.amount_cents, "has_quote": i.has_quote} for i in r.items],
        "flags": [flag_view(f) for f in r.flags],
        "can_export": r.status == "ready",
    }


def blocking(f: Flag) -> bool:
    """A flag blocks export while it is open, or when it's a violation the treasurer agreed with
    but hasn't fixed yet (fixing = editing the request and validating again)."""
    return f.status == "open" or (f.kind == "violation" and f.status == "accepted")


class RequestService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = RequestRepository(db)

    def _get(self, org_id: int, request_id: int) -> FundingRequest:
        r = self.repo.get(org_id, request_id)
        if r is None:
            raise HTTPException(404, "Funding request not found")
        return r

    def list(self, org_id: int) -> list[dict]:
        return [request_view(r) for r in self.repo.list(org_id)]

    def get(self, org_id: int, request_id: int) -> dict:
        return request_view(self._get(org_id, request_id))

    def _apply(self, r: FundingRequest, data: dict) -> None:
        name = (data.get("event_name") or "").strip()
        if not name:
            raise HTTPException(422, "Give the event a name.")
        try:
            r.event_date = date.fromisoformat(data["event_date"])
        except (KeyError, ValueError, TypeError):
            raise HTTPException(422, "Give a valid event date.")
        r.event_name = name
        r.expected_attendance = max(0, int(data.get("expected_attendance") or 0))
        r.open_to_all_students = bool(data.get("open_to_all_students", True))
        r.total_program_cost_cents = max(0, int(data.get("total_program_cost_cents") or 0))
        r.asa_balance_cents = max(0, int(data.get("asa_balance_cents") or 0))
        r.budget_id = data.get("budget_id")
        if data.get("event_id"):
            from ..repositories import EventRepository
            if EventRepository(self.db).get(r.org_id, data["event_id"]) is None:
                raise HTTPException(422, "Pick an event from the list.")
        r.event_id = data.get("event_id") or None
        items = data.get("items") or []
        if not items:
            raise HTTPException(422, "Add at least one item.")
        r.items.clear()
        r.flags.clear()          # edits invalidate the last check
        for it in items:
            if it.get("category") not in CATEGORIES:
                raise HTTPException(422, f"Unknown category {it.get('category')!r}.")
            amt = it.get("amount_cents")
            if not isinstance(amt, int) or amt < 0:
                raise HTTPException(422, "Item amounts must be $0 or more.")
            r.items.append(RequestItem(category=it["category"], description=(it.get("description") or "").strip()[:300],
                                       vendor=(it.get("vendor") or "").strip()[:200], amount_cents=amt,
                                       has_quote=bool(it.get("has_quote"))))
        r.status = "draft"
        r.validated_at = None

    def create(self, org_id: int, user_id: int, data: dict) -> dict:
        r = FundingRequest(org_id=org_id, created_by=user_id, event_name="", event_date=date.today())
        self._apply(r, data)
        self.db.add(r)
        self.db.commit()
        audit(self.db, user_id, "request.create", f"#{r.id} {r.event_name}")
        return request_view(r)

    def update(self, org_id: int, user_id: int, request_id: int, data: dict) -> dict:
        r = self._get(org_id, request_id)
        self._apply(r, data)
        self.db.commit()
        audit(self.db, user_id, "request.update", f"#{r.id}")
        return request_view(r)

    def _refresh_status(self, r: FundingRequest) -> None:
        r.status = "ready" if r.validated_at and not any(blocking(f) for f in r.flags) else "draft"

    def validate(self, org_id: int, request_id: int, user_id: int, run_agent) -> dict:
        r = self._get(org_id, request_id)
        res = run_agent(self.db, r, user_id)
        r.flags.clear()
        self.db.flush()
        for f in res["flags"]:
            r.flags.append(Flag(kind=f["kind"], source=f["source"], rule_id=f["rule_id"], item_id=f["item_id"],
                                message=f["message"], handbook_ref=f["handbook_ref"], status="open",
                                suggestion_id=f.get("suggestion_id")))
        r.validated_at = datetime.now(timezone.utc)
        self._refresh_status(r)
        self.db.commit()
        audit(self.db, user_id, "request.validate", f"#{r.id}: {len(res['flags'])} flag(s), mode={res['mode']}")
        return {"request": request_view(r), "summary": res["summary"], "mode": res["mode"], "flags": res["flags"]}

    def resolve_flag(self, org_id: int, user_id: int, request_id: int, flag_id: int, action: str,
                     reason: str | None) -> dict:
        r = self._get(org_id, request_id)
        f = next((x for x in r.flags if x.id == flag_id), None)
        if f is None:
            raise HTTPException(404, "Flag not found")
        if action not in ("accept", "dismiss"):
            raise HTTPException(422, "Action must be accept or dismiss")
        if action == "dismiss" and not (reason or "").strip():
            raise HTTPException(422, "Give a reason for dismissing this flag.")
        f.status = "accepted" if action == "accept" else "dismissed"
        f.reason = (reason or "").strip() or None
        decision = "accepted" if action == "accept" else "rejected"
        if f.suggestion_id:
            s = AgentRepository(self.db).suggestion(org_id, f.suggestion_id)
            if s:
                s.status = decision
        DecisionRepository(self.db).record(org_id, f"Flag on \"{r.event_name}\": {f.message[:120]}", decision,
                                           user_id, f.reason, f.suggestion_id)
        self._refresh_status(r)
        self.db.commit()
        return request_view(r)

    def export_pdf(self, org_id: int, user_id: int, request_id: int) -> tuple[bytes, str]:
        r = self._get(org_id, request_id)
        if r.status != "ready":
            raise HTTPException(409, "Resolve or dismiss every flag and validate before exporting.")
        pdf = build_packet(r)
        audit(self.db, user_id, "request.export", f"#{r.id}")
        safe = "".join(c if c.isalnum() else "_" for c in r.event_name)[:40]
        return pdf, f"UPAC_request_{safe}.pdf"


def build_packet(r: FundingRequest) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title=f"UPAC request: {r.event_name}")
    st = getSampleStyleSheet()
    els = [Paragraph("UPAC Funding Request Packet", st["Title"]),
           Paragraph(f"<b>Event:</b> {r.event_name} &nbsp; <b>Date:</b> {r.event_date.isoformat()} &nbsp; "
                     f"<b>Expected attendance:</b> {r.expected_attendance}", st["Normal"]),
           Paragraph(f"<b>Total program cost:</b> {money(r.total_program_cost_cents)} &nbsp; "
                     f"<b>Requested from UPAC:</b> {money(r.requested_cents)} &nbsp; "
                     f"<b>Open to all UP students:</b> {'Yes' if r.open_to_all_students else 'No'}", st["Normal"]),
           Spacer(1, 12)]
    rows = [["Category", "Description", "Vendor", "Quote", "Amount"]]
    for i in r.items:
        rows.append([i.category, Paragraph(i.description, st["Normal"]), i.vendor or "-",
                     "Yes" if i.has_quote else "No", money(i.amount_cents)])
    rows.append(["", "", "", "Total", money(r.requested_cents)])
    t = Table(rows, colWidths=[70, 200, 110, 45, 75])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -2), 0.5, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14213D")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("ALIGN", (-1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("FONTNAME", (-2, -1), (-1, -1), "Helvetica-Bold")]))
    els += [t, Spacer(1, 14), Paragraph("Compliance review", st["Heading2"])]
    if not r.flags:
        els.append(Paragraph("No rule problems were found by ClubLedger's checks.", st["Normal"]))
    for f in r.flags:
        cite = f" (Handbook {f.handbook_ref})" if f.handbook_ref else ""
        note = f" Treasurer's reason: {f.reason}" if f.reason else ""
        els.append(Paragraph(f"<b>{f.status.title()}</b> {f.kind}{cite}: {f.message}{note}", st["Normal"]))
    els += [Spacer(1, 18), Paragraph(
        "ClubLedger's checks are advisory and are not an official UPAC decision. Submit this packet through "
        "the official UPAC process.", st["Italic"])]
    doc.build(els)
    return buf.getvalue()
