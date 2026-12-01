"""Controllers for budgets, funding requests, reimbursements and approvals."""
from fastapi import APIRouter, Depends, File, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..agents import compliance, planner
from ..auth import ANY_ROLE, OFFICERS, Actor, require_roles
from ..db import get_db
from ..services.budgets import BudgetService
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
    line_item_id: int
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


@router.get("/approvals")
def approval_queue(actor: Actor = Depends(require_roles("treasurer", "adviser", action="approvals.list")),
                   db: Session = Depends(get_db)):
    return ApprovalService(db).queue(actor.org_id, actor.role)


@router.post("/approvals/{eid}")
def decide(eid: int, body: DecideIn, actor: Actor = Depends(require_roles("treasurer", "adviser", action="expense.approve")),
           db: Session = Depends(get_db)):
    return ApprovalService(db).decide(actor.org_id, actor.user.id, actor.role, eid, body.decision, body.reason)
