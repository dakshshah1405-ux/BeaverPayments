"""SASA features: event tags, reimbursements by event, vendor bills, treasurer-only approval,
marking paid (ASA / bank / UPAC), revenue, event sheets and the ledger."""
import csv
import io
from datetime import date

from sqlalchemy import select

from app.db import SessionLocal
from app.models import DecisionLog, Organization

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def _receipt(client, headers):
    return client.post("/api/receipts", files={"file": ("r.png", io.BytesIO(PNG), "image/png")},
                       headers=headers).json()["receipt_id"]


def _reimburse(client, headers, amount, **extra):
    body = {"receipt_id": _receipt(client, headers), "amount_cents": amount, "store": "Wegmans",
            "purchase_date": date.today().isoformat(), "description": "supplies", **extra}
    return client.post("/api/reimbursements", json=body, headers=headers)


def _signoff(on: bool):
    with SessionLocal() as db:
        db.scalar(select(Organization)).require_adviser_signoff = on
        db.commit()


# ---------------------------------------------------------------- event tags
def test_event_tags_crud_and_roles(env):
    client, info, as_ = env
    t, m = as_("treasurer"), as_("member")
    names = [e["name"] for e in client.get("/api/events", headers=m).json()]
    assert "Diwali Night" in names and "Garba Night" in names          # members see the dropdown
    assert client.post("/api/events", json={"name": "Holi"}, headers=m).status_code == 403
    assert client.post("/api/events", json={"name": "Holi"}, headers=as_("officer")).status_code == 403
    r = client.post("/api/events", json={"name": "Holi", "kind": "cultural", "planned_cents": 80000}, headers=t)
    assert r.status_code == 200 and r.json()["kind"] == "cultural"
    assert client.post("/api/events", json={"name": "holi"}, headers=t).status_code == 409       # same name
    assert client.post("/api/events", json={"name": "General"}, headers=t).status_code == 422    # built-in
    assert client.post("/api/events", json={"name": "X", "kind": "party"}, headers=t).status_code == 422
    hid = r.json()["id"]
    assert client.put(f"/api/events/{hid}", json={"active": False}, headers=t).json()["active"] is False
    assert "Holi" not in [e["name"] for e in client.get("/api/events", headers=m).json()]
    # an archived event can't be picked any more
    assert _reimburse(client, m, 1000, event_id=hid).status_code == 422


# ---------------------------------------------------------------- reimbursements tagged by event
def test_reimbursement_with_event_general_and_other(env):
    client, info, as_ = env
    m = as_("member")
    diwali = info["events"]["Diwali Night"]
    a = _reimburse(client, m, 2500, event_id=diwali).json()
    assert a["event_label"] == "Diwali Night" and a["line_item"] is None and a["funding_source"] == "club"
    assert a["payee_name"] == "Priya Patel"
    g = _reimburse(client, m, 1500).json()
    assert g["event_label"] == "General"
    o = _reimburse(client, m, 999, event_other="  Bollywood   Movie Night ").json()
    assert o["event"] is None and o["event_label"] == "Other: Bollywood Movie Night"
    # typing the name of an existing event uses the tag
    same = _reimburse(client, m, 500, event_other="garba night").json()
    assert same["event"]["id"] == info["events"]["Garba Night"]
    assert _reimburse(client, m, 500, funding_source="mystery").status_code == 422
    # the old form (budget line, no event) still works
    old = _reimburse(client, m, 700, line_item_id=info["lines"]["Food"]).json()
    assert old["line_item"]["category"] == "Food" and old["event_label"] == "General"


def test_event_budget_marks_over_budget(env):
    client, info, as_ = env
    cricket = info["events"]["Cricket Tournament"]        # $300 event budget
    r = _reimburse(client, as_("member"), 35000, event_id=cricket).json()
    assert r["over_budget"] is True


# ---------------------------------------------------------------- approvals and payment
def test_treasurer_only_approval_when_signoff_off(env):
    client, info, as_ = env
    _signoff(False)
    r = client.post(f"/api/approvals/{info['expenses']['dj_60000']}", json={"decision": "approve"}, headers=as_("treasurer"))
    assert r.status_code == 200 and r.json()["status"] == "approved"   # $600 but no adviser step


def test_adviser_step_still_works_when_signoff_on(env):
    client, info, as_ = env
    r = client.post(f"/api/approvals/{info['expenses']['dj_60000']}", json={"decision": "approve"}, headers=as_("treasurer"))
    assert r.json()["status"] == "waiting_adviser"


def test_officer_approves_treasurers_own_reimbursement(env):
    client, info, as_ = env
    t, o = as_("treasurer"), as_("officer")
    mine = _reimburse(client, t, 4000, event_id=info["events"]["Fall Social"]).json()
    assert client.post(f"/api/approvals/{mine['id']}", json={"decision": "approve"}, headers=t).status_code == 403
    queue = client.get("/api/approvals", headers=o).json()
    assert [e["id"] for e in queue] == [mine["id"]]                   # officers only see the treasurer's own
    other = info["expenses"]["lights_4299"]
    assert client.post(f"/api/approvals/{other}", json={"decision": "approve"}, headers=o).status_code == 403
    r = client.post(f"/api/approvals/{mine['id']}", json={"decision": "approve"}, headers=o)
    assert r.status_code == 200 and r.json()["status"] == "approved"


def test_vendor_bill_flow_and_payment(env):
    client, info, as_ = env
    t, o, m = as_("treasurer"), as_("officer"), as_("member")
    body = {"payee_name": "HUB Catering", "amount_cents": 45000, "event_id": info["events"]["Formal"],
            "due_date": "2027-03-01", "description": "Formal dinner deposit"}
    assert client.post("/api/vendor-bills", json=body, headers=m).status_code == 403
    vb = client.post("/api/vendor-bills", json=body, headers=o).json()
    assert vb["kind"] == "vendor" and vb["status"] == "pending" and vb["payee_name"] == "HUB Catering"
    assert client.post("/api/vendor-bills", json={**body, "payee_name": " "}, headers=o).status_code == 422
    # the treasurer may approve a vendor bill they entered themselves
    own = client.post("/api/vendor-bills", json={**body, "payee_name": "Party City", "amount_cents": 3000}, headers=t).json()
    assert client.post(f"/api/approvals/{own['id']}", json={"decision": "approve"}, headers=t).json()["status"] == "approved"

    # can't pay before approval
    assert client.post(f"/api/expenses/{vb['id']}/pay", json={"paid_from": "bank"}, headers=t).status_code == 409
    client.post(f"/api/approvals/{vb['id']}", json={"decision": "approve"}, headers=t)
    due = [e["id"] for e in client.get("/api/payments/due", headers=t).json()]
    assert vb["id"] in due
    assert client.post(f"/api/expenses/{vb['id']}/pay", json={"paid_from": "bank"}, headers=o).status_code == 403
    assert client.post(f"/api/expenses/{vb['id']}/pay", json={}, headers=t).status_code == 422     # where from?
    assert client.post(f"/api/expenses/{vb['id']}/pay", json={"paid_from": "upac"}, headers=t).status_code == 422
    paid = client.post(f"/api/expenses/{vb['id']}/pay", json={"paid_from": "asa", "payment_ref": "ASA form 118"},
                       headers=t).json()
    assert paid["status"] == "paid" and paid["paid_from"] == "asa" and paid["paid_by"] == "Daksh Shah"
    assert client.post(f"/api/expenses/{vb['id']}/pay", json={"paid_from": "asa"}, headers=t).status_code == 409
    with SessionLocal() as db:
        assert db.scalar(select(DecisionLog).where(DecisionLog.decision == "paid")) is not None


def test_upac_funded_items_are_paid_by_upac(env):
    client, info, as_ = env
    t = as_("treasurer")
    vb = client.post("/api/vendor-bills", json={"payee_name": "DJ Sound Co.", "amount_cents": 20000,
                                                "funding_source": "upac"}, headers=as_("officer")).json()
    client.post(f"/api/approvals/{vb['id']}", json={"decision": "approve"}, headers=t)
    paid = client.post(f"/api/expenses/{vb['id']}/pay", json={"paid_from": "bank"}, headers=t).json()
    assert paid["paid_from"] == "upac"


def test_treasurer_edits_event_and_funding_before_paying(env):
    client, info, as_ = env
    t = as_("treasurer")
    e = _reimburse(client, as_("member"), 1200, event_other="garba practice").json()
    r = client.put(f"/api/expenses/{e['id']}", json={"event_id": info["events"]["Garba Night"], "funding_source": "upac",
                                                     "line_item_id": info["lines"]["Decorations"]}, headers=t)
    assert r.status_code == 200
    v = r.json()
    assert v["event_label"] == "Garba Night" and v["funding_source"] == "upac" and v["line_item"]["category"] == "Decorations"
    assert client.put(f"/api/expenses/{e['id']}", json={"funding_source": "upac"}, headers=as_("officer")).status_code == 403


# ---------------------------------------------------------------- revenue, sheets, ledger
def test_event_sheet_totals(env):
    client, info, as_ = env
    t = as_("treasurer")
    garba = info["events"]["Garba Night"]
    # club-paid reimbursement from the bank, and ticket revenue
    e = _reimburse(client, as_("member"), 10000, event_id=garba).json()
    client.post(f"/api/approvals/{e['id']}", json={"decision": "approve"}, headers=t)
    client.post(f"/api/expenses/{e['id']}/pay", json={"paid_from": "bank"}, headers=t)
    assert client.post("/api/revenue", json={"amount_cents": 50000, "event_id": garba, "source": "tickets"},
                       headers=as_("officer")).status_code == 403
    rv = client.post("/api/revenue", json={"amount_cents": 50000, "event_id": garba, "source": "tickets",
                                           "deposited_to": "bank"}, headers=t)
    assert rv.status_code == 200
    s = client.get(f"/api/event-sheet?event_id={garba}", headers=t).json()
    tot = s["totals"]
    # seed: $950 UPAC catering (approved), $42.99 + $600 pending; new: $100 club from bank, $500 tickets
    assert tot["upac_cents"] == 95000 and tot["club_cents"] == 10000 and tot["club_bank_cents"] == 10000
    assert tot["cost_cents"] == 105000 and tot["pending_cents"] == 4299 + 60000
    assert tot["revenue_cents"] == 50000 and tot["net_cents"] == 50000 - 10000
    assert s["planned_cents"] == 400000 and len(s["upac_requests"]) == 1
    assert client.get(f"/api/event-sheet?event_id={garba}", headers=as_("member")).status_code == 403


def test_summary_includes_general_and_other(env):
    client, info, as_ = env
    m = as_("member")
    _reimburse(client, m, 999, event_other="Bollywood Night")
    rows = {r["label"]: r for r in client.get("/api/event-summary", headers=as_("treasurer")).json()}
    assert {"Diwali Night", "Garba Night", "General", "Other: Bollywood Night"} <= set(rows)
    assert rows["Diwali Night"]["revenue_cents"] == 125000 and rows["Diwali Night"]["club_cents"] == 11250
    assert rows["Fall Social"]["club_bank_cents"] == 8640
    assert rows["Other: Bollywood Night"]["pending_cents"] == 999


def test_absorb_other_into_tag(env):
    client, info, as_ = env
    t, m = as_("treasurer"), as_("member")
    _reimburse(client, m, 999, event_other="Bollywood Night")
    _reimburse(client, m, 501, event_other="Bollywood Night")
    others = client.get("/api/events/other-names", headers=t).json()
    assert others == [{"name": "Bollywood Night", "count": 2, "total_cents": 1500}]
    ev = client.post("/api/events", json={"name": "Bollywood Night", "kind": "social"}, headers=t).json()
    r = client.post(f"/api/events/{ev['id']}/absorb-other", json={"name": "Bollywood Night"}, headers=t).json()
    assert r["moved"] == 2
    assert client.get("/api/events/other-names", headers=t).json() == []


def test_ledger_filters_and_csv(env):
    client, info, as_ = env
    t = as_("treasurer")
    rows = client.get("/api/ledger", headers=t).json()
    types = {r["type"] for r in rows}
    assert {"reimbursement", "vendor", "revenue"} <= types
    assert all(r["amount_cents"] > 0 for r in rows if r["type"] == "revenue")
    assert all(r["amount_cents"] < 0 for r in rows if r["type"] != "revenue")
    bank = client.get("/api/ledger?account=bank", headers=t).json()
    assert {r["description"] for r in bank} == {"Pizza for the Fall Social", "Venmo ticket sales"}
    upac = client.get("/api/ledger?funding_source=upac", headers=t).json()
    assert [r["party"] for r in upac] == ["Choolaah"]
    diwali = client.get(f"/api/ledger?event={info['events']['Diwali Night']}", headers=t).json()
    assert {r["type"] for r in diwali} == {"reimbursement", "revenue"}
    res = client.get("/api/ledger.csv?kind=revenue", headers=t)
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/csv")
    out = list(csv.reader(io.StringIO(res.text)))
    assert out[0][0] == "date" and len(out) == 3 and {r[1] for r in out[1:]} == {"revenue"}
    assert client.get("/api/ledger", headers=as_("member")).status_code == 403


def test_paid_counts_as_spent_in_budget(env):
    client, info, as_ = env
    t = as_("treasurer")
    e = _reimburse(client, as_("member"), 5000, line_item_id=info["lines"]["Venue"]).json()
    client.post(f"/api/approvals/{e['id']}", json={"decision": "approve"}, headers=t)
    client.post(f"/api/expenses/{e['id']}/pay", json={"paid_from": "asa"}, headers=t)
    venue = next(li for b in client.get("/api/budgets", headers=t).json() if b["status"] == "active"
                 for li in b["line_items"] if li["category"] == "Venue")
    assert venue["spent_cents"] == 5000


def test_settings_treasurer_only(env):
    client, info, as_ = env
    assert client.put("/api/settings", json={"require_adviser_signoff": False}, headers=as_("officer")).status_code == 403
    r = client.put("/api/settings", json={"require_adviser_signoff": False}, headers=as_("treasurer"))
    assert r.json()["require_adviser_signoff"] is False


def test_setup_org_creates_empty_club(env):
    from app.models import EventTag, Expense, HandbookSection, Membership, User
    from app.setup_org import setup
    from app.db import Base, engine
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        info = setup(db, "SASA", "Real Treasurer", "rt@psu.edu")
        assert db.scalar(select(Organization)).require_adviser_signoff is False
        assert db.scalar(select(Membership)).role == "treasurer"
        assert len(db.scalars(select(User)).all()) == 1
        assert db.scalars(select(Expense)).all() == [] and db.scalars(select(EventTag)).all() == []
        assert db.scalar(select(HandbookSection)) is not None
        try:
            setup(db, "SASA", "Someone", "x@psu.edu")
            raise AssertionError("second setup should refuse")
        except SystemExit:
            pass
    assert info["treasurer_id"]
