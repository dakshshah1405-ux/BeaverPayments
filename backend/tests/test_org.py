"""UC-05 Year-End Handoff and UC-07 Manage Members & Roles (AI turned off)."""
import csv
import io
from datetime import datetime, timedelta, timezone

from app.auth import make_token
from app.db import SessionLocal
from app.models import AuditLog, Handoff


def clear_pending(client, info, as_):
    for key in ("lights_4299", "dj_60000"):
        r = client.post(f"/api/approvals/{info['expenses'][key]}", headers=as_("treasurer"),
                        json={"decision": "reject", "reason": "closing the year"})
        assert r.status_code == 200, r.text


# ---------------------------------------------------------------- UC-07
def test_invite_change_role_and_remove(env):
    client, info, as_ = env
    r = client.post("/api/members", headers=as_("treasurer"),
                    json={"name": "Neha Joshi", "email": "nkj5123@psu.edu", "role": "member"})
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["status"] == "invited" and m["warning"] is None

    # invited person shows on the sign-in page and joins on first sign-in
    users = client.get("/api/auth/dev-users").json()
    assert any(u["name"] == "Neha Joshi" and u["invited"] for u in users)
    tok = client.post("/api/auth/dev-login", json={"user_id": m["user_id"]}).json()["token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
    assert me["role"] == "member"

    r = client.put(f"/api/members/{m['id']}", headers=as_("treasurer"), json={"role": "officer"})
    assert r.json()["role"] == "officer"
    hist = client.get("/api/members", headers=as_("treasurer")).json()["history"]
    assert any("member -> officer" in h["detail"] for h in hist)

    assert client.delete(f"/api/members/{m['id']}", headers=as_("treasurer")).json()["status"] == "removed"
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_invite_rules(env):
    client, info, as_ = env
    r = client.post("/api/members", headers=as_("treasurer"), json={"name": "Sam", "email": "sam@gmail.com", "role": "member"})
    assert r.status_code == 200 and "psu.edu" in r.json()["warning"]
    r = client.post("/api/members", headers=as_("treasurer"), json={"name": "X", "email": "x@psu.edu", "role": "treasurer"})
    assert r.status_code == 422
    r = client.post("/api/members", headers=as_("treasurer"),
                    json={"name": "Priya", "email": "member.demo@psu.edu", "role": "member"})
    assert r.status_code == 409
    r = client.post("/api/members", headers=as_("officer"), json={"name": "Y", "email": "y@psu.edu", "role": "member"})
    assert r.status_code == 403
    # can't change the treasurer's role here
    members = client.get("/api/members", headers=as_("treasurer")).json()["members"]
    tre = next(m for m in members if m["role"] == "treasurer")
    assert client.put(f"/api/members/{tre['id']}", headers=as_("treasurer"), json={"role": "member"}).status_code == 422


# ---------------------------------------------------------------- UC-05
def test_handoff_blocked_by_open_items(env):
    client, info, as_ = env
    r = client.post("/api/handoff", headers=as_("treasurer"))
    assert r.status_code == 409
    items = r.json()["detail"]["open_items"]
    assert len(items) == 2 and all("Reimbursement" in i for i in items)


def test_handoff_full_flow(env):
    client, info, as_ = env
    clear_pending(client, info, as_)
    r = client.post("/api/handoff", headers=as_("treasurer"))
    assert r.status_code == 200, r.text
    h = r.json()["handoff"]
    assert r.json()["mode"] == "manual" and "What was spent" in h["summary"]   # AI off -> template

    officer = info["users"]["officer"]
    # adviser can't be picked, summary can't be empty
    assert client.post(f"/api/handoff/{h['id']}/approve", headers=as_("treasurer"),
                       json={"summary": "x", "to_user_id": info["users"]["adviser"]}).status_code == 422
    assert client.post(f"/api/handoff/{h['id']}/approve", headers=as_("treasurer"),
                       json={"summary": " ", "to_user_id": officer}).status_code == 422
    r = client.post(f"/api/handoff/{h['id']}/approve", headers=as_("treasurer"),
                    json={"summary": h["summary"] + "\n- Book the HUB early.", "to_user_id": officer})
    assert r.status_code == 200 and r.json()["handoff"]["status"] == "waiting_accept"

    pdf = client.get(f"/api/handoff/{h['id']}/report.pdf", headers=as_("treasurer"))
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    rows = list(csv.reader(io.StringIO(client.get(f"/api/handoff/{h['id']}/report.csv", headers=as_("treasurer")).text)))
    assert rows[0][0] == "expense_id" and len(rows) > 5

    # the edited summary is in the Decision Log
    assert any(d["subject"] == "Audit Agent: handoff summary" and d["decision"] == "edited"
               for d in client.get("/api/decisions", headers=as_("treasurer")).json())

    # only the picked person can accept
    assert client.post(f"/api/handoff/{h['id']}/accept", headers=as_("member")).status_code == 403
    inc = client.get("/api/handoff/incoming", headers=as_("officer")).json()["handoff"]
    assert inc["id"] == h["id"]
    assert client.post(f"/api/handoff/{h['id']}/accept", headers=as_("officer")).json()["handoff"]["status"] == "done"

    assert client.get("/api/auth/me", headers=as_("officer")).json()["role"] == "treasurer"
    old = as_("treasurer")
    assert client.get("/api/auth/me", headers=old).json()["role"] == "viewer"
    # old treasurer is read-only: can look, can't approve or submit
    assert client.get("/api/budgets", headers=old).status_code == 200
    assert client.post("/api/members", headers=old, json={"name": "Z", "email": "z@psu.edu", "role": "member"}).status_code == 403
    assert client.post("/api/assistant", headers=old, json={"text": "hi"}).status_code == 403


def test_handoff_reminder_after_7_days(env):
    client, info, as_ = env
    clear_pending(client, info, as_)
    h = client.post("/api/handoff", headers=as_("treasurer")).json()["handoff"]
    client.post(f"/api/handoff/{h['id']}/approve", headers=as_("treasurer"),
                json={"summary": h["summary"], "to_user_id": info["users"]["officer"]})
    with SessionLocal() as db:
        row = db.get(Handoff, h["id"])
        row.sent_at = datetime.now(timezone.utc) - timedelta(days=8)
        db.commit()
    st = client.get("/api/handoff", headers=as_("treasurer")).json()
    assert st["handoff"]["status"] == "waiting_accept"   # old treasurer still in charge
    with SessionLocal() as db:
        assert db.query(AuditLog).filter(AuditLog.detail.like("%Reminder: please accept%")).count() == 1
    assert client.get("/api/auth/me", headers=as_("treasurer")).json()["role"] == "treasurer"
