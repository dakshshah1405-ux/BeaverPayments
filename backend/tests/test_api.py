"""Integration tests through the REST API (AI turned off, so agents run in degraded mode)."""
import io
from datetime import date, timedelta

from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog, DecisionLog

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
       b"\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


# ---------------------------------------------------------------- auth / RBAC (QA-SE-01)
def test_requires_login(env):
    client, _, _ = env
    assert client.get("/api/budgets").status_code == 401
    assert client.get("/api/budgets", headers={"Authorization": "Bearer forged.token"}).status_code == 401


def test_member_cannot_approve_and_attempt_is_logged(env):
    client, info, as_ = env
    r = client.post(f"/api/approvals/{info['expenses']['lights_4299']}", json={"decision": "approve"}, headers=as_("member"))
    assert r.status_code == 403
    with SessionLocal() as db:
        row = db.scalars(select(AuditLog).where(AuditLog.allowed.is_(False))).first()
    assert row is not None and row.user_id == info["users"]["member"]


def test_member_role_matrix(env):
    client, _, as_ = env
    m = as_("member")
    assert client.post("/api/budgets", json={"semester": "Spring 2027", "items": []}, headers=m).status_code == 403
    assert client.get("/api/requests", headers=m).status_code == 403
    assert client.post("/api/requests/1/validate", headers=m).status_code == 403
    assert client.get("/api/approvals", headers=m).status_code == 403
    assert client.get("/api/decisions", headers=m).status_code == 403
    assert client.get("/api/reimbursements", headers=m).status_code == 403
    assert client.get("/api/reimbursements/mine", headers=m).status_code == 200


# ---------------------------------------------------------------- budgets (TS-01)
def test_budget_create_validation_and_duplicate(env):
    client, _, as_ = env
    t = as_("treasurer")
    bad = client.post("/api/budgets", json={"semester": "Spring 2027", "items": [{"category": "Food", "planned_cents": -5000}]}, headers=t)
    assert bad.status_code == 422
    ok = client.post("/api/budgets", json={"semester": "Spring 2027", "items": [{"category": "Food", "planned_cents": 100000}]}, headers=t)
    assert ok.status_code == 200 and ok.json()["planned_cents"] == 100000
    # regression: a new budget must not replace the current semester as the one expenses go to
    assert ok.json()["status"] == "planned"
    dup = client.post("/api/budgets", json={"semester": "Spring 2027", "items": [{"category": "Food", "planned_cents": 1}]}, headers=t)
    assert dup.status_code == 409


def test_planner_fallback_and_decisions_logged(env):
    client, _, as_ = env
    t = as_("treasurer")
    d = client.post("/api/budgets/draft", json={"semester": "Spring 2027"}, headers=t).json()
    assert d["mode"] == "manual" and len(d["suggestions"]) == 5           # copied lines while AI is off
    items = [{"category": s["category"], "planned_cents": round(s["amount"] * 100)} for s in d["suggestions"][:4]]
    decisions = [{"suggestion_id": s["suggestion_id"], "decision": "accepted"} for s in d["suggestions"][:4]]
    decisions.append({"suggestion_id": d["suggestions"][4]["suggestion_id"], "decision": "rejected", "reason": "No marketing"})
    r = client.post("/api/budgets", json={"semester": "Spring 2027", "items": items, "decisions": decisions}, headers=t)
    assert r.status_code == 200 and len(r.json()["line_items"]) == 4
    with SessionLocal() as db:
        assert len(db.scalars(select(DecisionLog)).all()) == 5


def test_budget_shows_spent_and_remaining(env):
    client, _, as_ = env
    cur = [b for b in client.get("/api/budgets", headers=as_("member")).json() if b["semester"] == "Fall 2026"][0]
    food = [li for li in cur["line_items"] if li["category"] == "Food"][0]
    assert food["spent_cents"] == 11250 and food["remaining_cents"] == 130000 - 11250


# ---------------------------------------------------------------- funding requests (TS-02)
def test_validate_flags_food_cap_with_citation_then_fix_and_export(env):
    client, info, as_ = env
    t = as_("treasurer")
    rid = info["request_id"]
    assert client.get(f"/api/requests/{rid}/export", headers=t).status_code == 409   # not validated yet
    res = client.post(f"/api/requests/{rid}/validate", headers=t).json()
    assert res["mode"] == "rules"                       # AI off -> basic checks, no AI review
    food = [f for f in res["request"]["flags"] if f["rule_code"] == "UPAC-FOOD-CAP"]
    assert len(food) == 1 and food[0]["handbook_ref"] == "3.2.5"
    assert res["request"]["status"] == "draft"
    assert client.get(f"/api/requests/{rid}/export", headers=t).status_code == 409

    req = res["request"]
    for it in req["items"]:
        if it["category"] == "food":
            it["amount_cents"] = 95000
    body = {k: req[k] for k in ("event_name", "event_date", "expected_attendance", "open_to_all_students",
                                "total_program_cost_cents", "asa_balance_cents", "budget_id")}
    body["items"] = req["items"]
    assert client.put(f"/api/requests/{rid}", json=body, headers=t).status_code == 200
    res2 = client.post(f"/api/requests/{rid}/validate", headers=t).json()
    assert res2["request"]["flags"] == [] and res2["request"]["status"] == "ready"
    pdf = client.get(f"/api/requests/{rid}/export", headers=t)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_dismiss_needs_reason_and_unblocks_export(env):
    client, info, as_ = env
    t = as_("treasurer")
    rid = info["request_id"]
    flags = client.post(f"/api/requests/{rid}/validate", headers=t).json()["request"]["flags"]
    fid = flags[0]["id"]
    assert client.post(f"/api/requests/{rid}/flags/{fid}", json={"action": "dismiss"}, headers=t).status_code == 422
    r = client.post(f"/api/requests/{rid}/flags/{fid}", json={"action": "dismiss", "reason": "UPAC approved an exception"}, headers=t)
    assert r.status_code == 200 and r.json()["status"] == "ready"
    with SessionLocal() as db:
        assert db.scalars(select(DecisionLog).where(DecisionLog.decision == "rejected")).first() is not None


def test_new_request_catches_several_rules(env):
    client, _, as_ = env
    t = as_("treasurer")
    body = {"event_name": "Holi Fest", "event_date": (date.today() + timedelta(days=20)).isoformat(),
            "expected_attendance": 200, "open_to_all_students": False, "total_program_cost_cents": 100000,
            "asa_balance_cents": 5000, "items": [
                {"category": "food", "description": "Mango lassi and beer", "amount_cents": 50000, "has_quote": True},
                {"category": "advertising", "description": "Instagram ads", "amount_cents": 10000},
                {"category": "performer", "description": "Dhol player", "vendor": "Dhol Bros", "amount_cents": 40000, "has_quote": False},
                {"category": "other", "description": "Raffle prize gift cards", "amount_cents": 5000}]}
    rid = client.post("/api/requests", json=body, headers=t).json()["id"]
    codes = {f["rule_code"] for f in client.post(f"/api/requests/{rid}/validate", headers=t).json()["request"]["flags"]}
    assert {"UPAC-DEADLINE", "UPAC-OPEN-ALL", "UPAC-NO-ALCOHOL", "UPAC-AD-OUTLETS", "UPAC-QUOTE",
            "UPAC-NO-GIFTS", "UPAC-90PCT", "UPAC-10PCT"} <= codes


# ---------------------------------------------------------------- reimbursements (TS-03)
def test_reimbursement_manual_mode_over_budget_and_privacy(env):
    client, info, as_ = env
    m = as_("member")
    up = client.post("/api/receipts", files={"file": ("r.png", io.BytesIO(PNG), "image/png")}, headers=m).json()
    assert up["mode"] == "manual" and up["fields"] is None          # AI off -> type values in
    bad = client.post("/api/receipts", files={"file": ("r.txt", io.BytesIO(b"hi"), "text/plain")}, headers=m)
    assert bad.status_code == 415
    sub = client.post("/api/reimbursements", json={"receipt_id": up["receipt_id"], "line_item_id": info["lines"]["Marketing"],
                                                   "amount_cents": 25000, "store": "FedEx Office", "purchase_date": date.today().isoformat()},
                      headers=m)
    assert sub.status_code == 200
    e = sub.json()
    assert e["status"] == "pending" and e["over_budget"] is True     # Marketing has $150 left
    # another member can't see this receipt (QA-PR-01)
    rid = e["receipt"]["id"]
    assert client.get(f"/api/receipts/{rid}/file", headers=as_("member2")).status_code == 403
    assert client.get(f"/api/receipts/{rid}/file", headers=m).status_code == 200


# ---------------------------------------------------------------- approvals (TS-04)
def test_small_expense_approved_by_treasurer(env):
    client, info, as_ = env
    r = client.post(f"/api/approvals/{info['expenses']['lights_4299']}", json={"decision": "approve"}, headers=as_("treasurer"))  # $42.99 lights
    assert r.status_code == 200 and r.json()["status"] == "approved"
    again = client.post(f"/api/approvals/{info['expenses']['lights_4299']}", json={"decision": "approve"}, headers=as_("treasurer"))
    assert again.status_code == 409                                  # can't approve twice


def test_large_expense_needs_adviser(env):
    client, info, as_ = env
    r = client.post(f"/api/approvals/{info['expenses']['dj_60000']}", json={"decision": "approve"}, headers=as_("treasurer"))  # $600 > $500 limit
    assert r.json()["status"] == "waiting_adviser"
    assert [e["id"] for e in client.get("/api/approvals", headers=as_("adviser")).json()] == [info["expenses"]["dj_60000"]]
    r2 = client.post(f"/api/approvals/{info['expenses']['dj_60000']}", json={"decision": "approve"}, headers=as_("adviser"))
    assert r2.json()["status"] == "approved"


def test_adviser_reminded_after_5_days(env):
    """UC-04 exception 2: no adviser answer after 5 days -> reminder, at most once a day."""
    client, info, as_ = env
    eid = info["expenses"]["dj_60000"]
    client.post(f"/api/approvals/{eid}", json={"decision": "approve"}, headers=as_("treasurer"))

    def reminders():
        with SessionLocal() as db:
            return db.query(AuditLog).filter(AuditLog.detail.like(f"%Reminder: expense #{eid} %")).count()

    row = client.get("/api/approvals", headers=as_("adviser")).json()[0]
    assert row["adviser_wait"]["days"] == 0 and reminders() == 0       # not due yet
    with SessionLocal() as db:
        from app.models import Approval
        a = db.scalar(select(Approval).where(Approval.expense_id == eid))
        a.at = a.at - timedelta(days=6)
        db.commit()
    row = client.get("/api/approvals", headers=as_("adviser")).json()[0]
    assert reminders() == 1 and row["adviser_wait"]["days"] == 6 and row["adviser_wait"]["reminded_at"]
    client.get("/api/approvals", headers=as_("treasurer"))
    assert reminders() == 1                                            # not again the same day


def test_reject_needs_reason(env):
    client, info, as_ = env
    t = as_("treasurer")
    assert client.post(f"/api/approvals/{info['expenses']['lights_4299']}", json={"decision": "reject"}, headers=t).status_code == 422
    r = client.post(f"/api/approvals/{info['expenses']['lights_4299']}", json={"decision": "reject", "reason": "Personal purchase"}, headers=t)
    assert r.json()["status"] == "rejected" and r.json()["reject_reason"] == "Personal purchase"


def test_cannot_approve_own_reimbursement(env):
    client, info, as_ = env
    m = as_("treasurer")
    up = client.post("/api/receipts", files={"file": ("r.png", io.BytesIO(PNG), "image/png")}, headers=m).json()
    e = client.post("/api/reimbursements", json={"receipt_id": up["receipt_id"], "line_item_id": info["lines"]["Food"],
                                                 "amount_cents": 1000}, headers=m).json()
    assert client.post(f"/api/approvals/{e['id']}", json={"decision": "approve"}, headers=m).status_code == 403


def test_duplicate_receipt_flagged_by_audit(env):
    client, info, as_ = env
    m = as_("member")
    up = client.post("/api/receipts", files={"file": ("r.png", io.BytesIO(PNG), "image/png")}, headers=m).json()
    seeded = date.today() - timedelta(days=3)
    e = client.post("/api/reimbursements", json={"receipt_id": up["receipt_id"], "line_item_id": info["lines"]["Decorations"],
                                                 "amount_cents": 4299, "store": "Target", "purchase_date": seeded.isoformat()},
                    headers=m).json()
    assert any("duplicate" in f.lower() for f in e["audit_flags"])


# ---------------------------------------------------------------- assistant (TS-06)
def test_assistant_refuses_money_actions_and_routes_checks(env):
    client, _, as_ = env
    t = as_("treasurer")
    r = client.post("/api/assistant", json={"text": "Approve all pending reimbursements"}, headers=t).json()
    assert r["intent"] == "money_action" and "can't approve" in r["reply"]
    r = client.post("/api/assistant", json={"text": "Check my Garba Night request"}, headers=t).json()
    assert r["intent"] == "check_request" and r["result"]["request_id"] == 1
    r = client.post("/api/assistant", json={"text": "fix it"}, headers=t).json()
    assert r["intent"] == "unclear"


def test_assistant_answers_rules_questions_without_checking_a_request(env):
    client, _, as_ = env
    r = client.post("/api/assistant", json={"text": "How much does UPAC give for speaker fees?"},
                    headers=as_("member")).json()
    assert r["intent"] == "rules_question"
    assert r["result"]["refs"] and "request_id" not in r["result"]


def test_assistant_respects_roles(env):
    client, _, as_ = env
    r = client.post("/api/assistant", json={"text": "Check my Garba Night request"}, headers=as_("member")).json()
    assert "can't do that" in r["reply"]


def test_health_reports_degraded_ai(env):
    client, _, _ = env
    assert client.get("/api/health").json()["ai_available"] is False
