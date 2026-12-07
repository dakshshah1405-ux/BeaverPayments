"""Controllers for budgets, funding requests, reimbursements and approvals."""
from fastapi import APIRouter, Depends, File, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..agents import compliance, planner
from ..auth import ANY_ROLE, OFFICERS, Actor, require_roles
from ..db import get_db
from ..services.budgets import BudgetService
from ..services.events import EventService, SettingsService
from ..services.ledger import LedgerService, RevenueService
from ..services.reimbursements import ApprovalService, ReimburseService
from ..services.requests import RequestService

router = APIRouter(prefix="/api", tags=["finance"])


# ---------------------------------------------------------------- budgets (UC-01)
class BudgetIn(BaseModel):
    semester: str
    items: list[dict]
    decisions: list[dict] = []


class DraftIn(BaseModel):
    semester: str
    notes: str = ""


@router.get("/budgets")
def list_budgets(actor: Actor = Depends(require_roles(*ANY_ROLE)), db: Session = Depends(get_db)):
    return BudgetService(db).list(actor.org_id)


@router.post("/budgets")
def create_budget(body: BudgetIn, actor: Actor = Depends(require_roles("treasurer", action="budget.create")),
                  db: Session = Depends(get_db)):
    return BudgetService(db).create(actor.org_id, actor.user.id, body.semester, body.items, body.decisions)


@router.post("/budgets/draft")
def draft_budget(body: DraftIn, actor: Actor = Depends(require_roles("treasurer", action="budget.draft")),
                 db: Session = Depends(get_db)):
    res = planner.run(db, actor.org_id, actor.user.id, body.semester, body.notes)
    db.commit()
    return res


# ---------------------------------------------------------------- funding requests (UC-02)
class RequestIn(BaseModel):
    event_name: str
    event_date: str
    expected_attendance: int = 0
    open_to_all_students: bool = True
    total_program_cost_cents: int = 0
    asa_balance_cents: int = 0
    budget_id: int | None = None
    event_id: int | None = None
    items: list[dict]


class FlagAction(BaseModel):
    action: str
    reason: str | None = None


@router.get("/requests")
def list_requests(actor: Actor = Depends(require_roles(*OFFICERS, "adviser")), db: Session = Depends(get_db)):
    return RequestService(db).list(actor.org_id)


@router.get("/requests/{rid}")
def get_request(rid: int, actor: Actor = Depends(require_roles(*OFFICERS, "adviser")), db: Session = Depends(get_db)):
    return RequestService(db).get(actor.org_id, rid)


@router.post("/requests")
def create_request(body: RequestIn, actor: Actor = Depends(require_roles(*OFFICERS, action="request.create")),
                   db: Session = Depends(get_db)):
    return RequestService(db).create(actor.org_id, actor.user.id, body.model_dump())


@router.put("/requests/{rid}")
def update_request(rid: int, body: RequestIn, actor: Actor = Depends(require_roles(*OFFICERS, action="request.update")),
                   db: Session = Depends(get_db)):
    return RequestService(db).update(actor.org_id, actor.user.id, rid, body.model_dump())


@router.post("/requests/{rid}/validate")
def validate_request(rid: int, actor: Actor = Depends(require_roles(*OFFICERS, action="request.validate")),
                     db: Session = Depends(get_db)):
    return RequestService(db).validate(actor.org_id, rid, actor.user.id, run_agent=compliance.run)


@router.post("/requests/{rid}/flags/{fid}")
def resolve_flag(rid: int, fid: int, body: FlagAction,
                 actor: Actor = Depends(require_roles("treasurer", action="flag.resolve")), db: Session = Depends(get_db)):
    return RequestService(db).resolve_flag(actor.org_id, actor.user.id, rid, fid, body.action, body.reason)


@router.get("/requests/{rid}/export")
def export_request(rid: int, actor: Actor = Depends(require_roles(*OFFICERS, action="request.export")),
                   db: Session = Depends(get_db)):
    pdf, name = RequestService(db).export_pdf(actor.org_id, actor.user.id, rid)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ---------------------------------------------------------------- reimbursements (UC-03)
class SubmitIn(BaseModel):
    receipt_id: int
    line_item_id: int | None = None
    event_id: int | None = None
    event_other: str | None = None
    funding_source: str = "club"
    amount_cents: int
    store: str | None = None
    purchase_date: str | None = None
    description: str = ""
    suggestion_id: int | None = None


@router.post("/receipts")
async def upload_receipt(file: UploadFile = File(...), actor: Actor = Depends(require_roles(*ANY_ROLE)),
                         db: Session = Depends(get_db)):
    data = await file.read()
    return ReimburseService(db).upload_receipt(actor.org_id, actor.user.id, data, file.content_type or "")


@router.get("/receipts/{rid}/file")
def receipt_file(rid: int, actor: Actor = Depends(require_roles(*ANY_ROLE)), db: Session = Depends(get_db)):
    data, mt = ReimburseService(db).receipt_file(actor.org_id, actor.user.id, actor.role, rid)
    return Response(data, media_type=mt)


@router.post("/reimbursements")
def submit_reimbursement(body: SubmitIn, actor: Actor = Depends(require_roles(*ANY_ROLE)), db: Session = Depends(get_db)):
    return ReimburseService(db).submit(actor.org_id, actor.user.id, body.model_dump())


@router.get("/reimbursements/mine")
def my_reimbursements(actor: Actor = Depends(require_roles(*ANY_ROLE)), db: Session = Depends(get_db)):
    return ReimburseService(db).mine(actor.org_id, actor.user.id)


@router.get("/reimbursements")
def all_reimbursements(actor: Actor = Depends(require_roles(*OFFICERS, "adviser", action="reimbursements.list")),
                       db: Session = Depends(get_db)):
    return ReimburseService(db).all(actor.org_id)


# ---------------------------------------------------------------- approvals (UC-04)
class DecideIn(BaseModel):
    decision: str
    reason: str | None = None


# Officers can open the queue too: they decide on the treasurer's own reimbursements.
@router.get("/approvals")
def approval_queue(actor: Actor = Depends(require_roles("treasurer", "officer", "adviser", action="approvals.list")),
                   db: Session = Depends(get_db)):
    return ApprovalService(db).queue(actor.org_id, actor.user.id, actor.role)


@router.post("/approvals/{eid}")
def decide(eid: int, body: DecideIn,
           actor: Actor = Depends(require_roles("treasurer", "officer", "adviser", action="expense.approve")),
           db: Session = Depends(get_db)):
    return ApprovalService(db).decide(actor.org_id, actor.user.id, actor.role, eid, body.decision, body.reason)


# ---------------------------------------------------------------- vendor bills, edits, payments (SASA)
class VendorBillIn(BaseModel):
    payee_name: str
    amount_cents: int
    event_id: int | None = None
    event_other: str | None = None
    funding_source: str = "club"
    due_date: str | None = None
    description: str = ""
    receipt_id: int | None = None
    line_item_id: int | None = None


class PayIn(BaseModel):
    paid_from: str | None = None
    paid_at: str | None = None
    payment_ref: str | None = None


@router.post("/vendor-bills")
def submit_vendor_bill(body: VendorBillIn, actor: Actor = Depends(require_roles(*OFFICERS, action="vendor.submit")),
                       db: Session = Depends(get_db)):
    return ReimburseService(db).submit_vendor_bill(actor.org_id, actor.user.id, body.model_dump())


@router.get("/vendor-bills")
def list_vendor_bills(actor: Actor = Depends(require_roles(*OFFICERS, "adviser", "viewer", action="vendor.list")),
                      db: Session = Depends(get_db)):
    return ReimburseService(db).all(actor.org_id, kind="vendor")


@router.put("/expenses/{eid}")
def update_expense(eid: int, body: dict, actor: Actor = Depends(require_roles("treasurer", action="expense.update")),
                   db: Session = Depends(get_db)):
    allowed = {"event_id", "event_other", "funding_source", "line_item_id", "payee_name", "due_date", "description"}
    return ReimburseService(db).update(actor.org_id, actor.user.id, eid, {k: v for k, v in body.items() if k in allowed})


@router.get("/payments/due")
def payments_due(actor: Actor = Depends(require_roles("treasurer", action="payments.list")), db: Session = Depends(get_db)):
    return ApprovalService(db).to_pay(actor.org_id)


@router.post("/expenses/{eid}/pay")
def pay_expense(eid: int, body: PayIn, actor: Actor = Depends(require_roles("treasurer", action="expense.pay")),
                db: Session = Depends(get_db)):
    return ApprovalService(db).pay(actor.org_id, actor.user.id, eid, body.model_dump())


# ---------------------------------------------------------------- event tags and settings (SASA)
class EventIn(BaseModel):
    name: str | None = None
    kind: str | None = None
    event_date: str | None = None
    semester: str | None = None
    planned_cents: int | None = None
    active: bool | None = None


class AbsorbIn(BaseModel):
    name: str


@router.get("/events")
def list_events(include_archived: bool = False, actor: Actor = Depends(require_roles(*ANY_ROLE)),
                db: Session = Depends(get_db)):
    return EventService(db).list(actor.org_id, include_archived and actor.role != "member")


@router.post("/events")
def create_event(body: EventIn, actor: Actor = Depends(require_roles("treasurer", action="event.create")),
                 db: Session = Depends(get_db)):
    return EventService(db).create(actor.org_id, actor.user.id, body.model_dump(exclude_unset=True))


@router.put("/events/{evid}")
def update_event(evid: int, body: EventIn, actor: Actor = Depends(require_roles("treasurer", action="event.update")),
                 db: Session = Depends(get_db)):
    return EventService(db).update(actor.org_id, actor.user.id, evid, body.model_dump(exclude_unset=True))


@router.get("/events/other-names")
def other_event_names(actor: Actor = Depends(require_roles("treasurer", action="event.others")),
                      db: Session = Depends(get_db)):
    return EventService(db).other_names(actor.org_id)


@router.post("/events/{evid}/absorb-other")
def absorb_other(evid: int, body: AbsorbIn, actor: Actor = Depends(require_roles("treasurer", action="event.absorb")),
                 db: Session = Depends(get_db)):
    return EventService(db).absorb_other(actor.org_id, actor.user.id, evid, body.name)


@router.get("/settings")
def get_settings(actor: Actor = Depends(require_roles(*OFFICERS, "adviser")), db: Session = Depends(get_db)):
    return SettingsService(db).get(actor.org_id)


@router.put("/settings")
def update_settings(body: dict, actor: Actor = Depends(require_roles("treasurer", action="settings.update")),
                    db: Session = Depends(get_db)):
    return SettingsService(db).update(actor.org_id, actor.user.id, body)


# ---------------------------------------------------------------- revenue, event sheets, ledger (SASA)
class RevenueIn(BaseModel):
    amount_cents: int | None = None
    event_id: int | None = None
    source: str | None = None
    description: str | None = None
    received_on: str | None = None
    deposited_to: str | None = None


READERS = (*OFFICERS, "adviser", "viewer")   # read-only pages; a former treasurer keeps access


@router.get("/revenue")
def list_revenue(actor: Actor = Depends(require_roles(*READERS, action="revenue.list")), db: Session = Depends(get_db)):
    return RevenueService(db).list(actor.org_id)


@router.post("/revenue")
def create_revenue(body: RevenueIn, actor: Actor = Depends(require_roles("treasurer", action="revenue.create")),
                   db: Session = Depends(get_db)):
    return RevenueService(db).create(actor.org_id, actor.user.id, body.model_dump(exclude_unset=True))


@router.put("/revenue/{rid}")
def update_revenue(rid: int, body: RevenueIn, actor: Actor = Depends(require_roles("treasurer", action="revenue.update")),
                   db: Session = Depends(get_db)):
    return RevenueService(db).update(actor.org_id, actor.user.id, rid, body.model_dump(exclude_unset=True))


@router.delete("/revenue/{rid}")
def delete_revenue(rid: int, actor: Actor = Depends(require_roles("treasurer", action="revenue.delete")),
                   db: Session = Depends(get_db)):
    return RevenueService(db).delete(actor.org_id, actor.user.id, rid)


@router.get("/event-summary")
def event_summary(actor: Actor = Depends(require_roles(*READERS, action="events.summary")), db: Session = Depends(get_db)):
    return LedgerService(db).summary(actor.org_id)


@router.get("/event-sheet")
def event_sheet(event_id: int | None = None, other: str | None = None,
                actor: Actor = Depends(require_roles(*READERS, action="events.sheet")), db: Session = Depends(get_db)):
    """One event's income and spending; with neither argument, the General sheet."""
    return LedgerService(db).sheet(actor.org_id, event_id, other)


def _ledger_filters(kind, event, funding_source, account, status, date_from, date_to) -> dict:
    return {"kind": kind, "event": event, "funding_source": funding_source, "account": account, "status": status,
            "date_from": date_from, "date_to": date_to}


@router.get("/ledger")
def ledger(kind: str | None = None, event: str | None = None, funding_source: str | None = None,
           account: str | None = None, status: str | None = None, date_from: str | None = None,
           date_to: str | None = None, actor: Actor = Depends(require_roles(*READERS, action="ledger.list")),
           db: Session = Depends(get_db)):
    return LedgerService(db).ledger(actor.org_id, _ledger_filters(kind, event, funding_source, account, status,
                                                                  date_from, date_to))


@router.get("/ledger.csv")
def ledger_csv(kind: str | None = None, event: str | None = None, funding_source: str | None = None,
               account: str | None = None, status: str | None = None, date_from: str | None = None,
               date_to: str | None = None, actor: Actor = Depends(require_roles(*READERS, action="ledger.export")),
               db: Session = Depends(get_db)):
    data = LedgerService(db).ledger_csv(actor.org_id, _ledger_filters(kind, event, funding_source, account, status,
                                                                      date_from, date_to))
    return Response(data, media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="ledger.csv"'})
