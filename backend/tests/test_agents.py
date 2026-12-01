"""Unit tests for the agent safety checks, with the Claude API replaced by a fake."""
from datetime import date

from app.agents import compliance, gateway
from app.db import SessionLocal
from app.models import FundingRequest
from app.rules.engine import check_request
from app.repositories import RuleRepository


def _fake_run_tools(flags):
    def fake(task, system, content, tools, handlers, schema, **kw):
        # the agent's tools must be read-only
        assert {t["name"] for t in tools} == {"get_request", "list_rules", "search_handbook"}
        assert handlers["search_handbook"]({"query": "food per event"})[0]["section"] == "3.2.5"
        return {"flags": flags, "summary": "fake"}, []
    return fake


def test_invented_citation_becomes_question(env, monkeypatch):
    monkeypatch.setattr(gateway, "run_tools", _fake_run_tools([
        {"kind": "violation", "rule_code": "UPAC-MADE-UP", "handbook_ref": "9.9.9", "item_id": None,
         "message": "Made-up rule"},
        {"kind": "violation", "rule_code": "UPAC-FOOD-CAP", "handbook_ref": "3.2.5", "item_id": None,
         "message": "Food is over $1,000"},
    ]))
    with SessionLocal() as db:
        req = db.get(FundingRequest, 1)
        res = compliance.run(db, req, user_id=1)
    by_msg = {f["message"]: f for f in res["flags"]}
    assert by_msg["Made-up rule"]["kind"] == "question" and by_msg["Made-up rule"]["handbook_ref"] is None
    assert by_msg["Food is over $1,000"]["kind"] == "violation"
    assert res["mode"] == "agent"
    # the engine's food hit is not duplicated next to the agent's
    assert sum(1 for f in res["flags"] if f["rule_code"] == "UPAC-FOOD-CAP") == 1


def test_engine_hit_added_when_agent_misses_it(env, monkeypatch):
    monkeypatch.setattr(gateway, "run_tools", _fake_run_tools([]))   # agent finds nothing
    with SessionLocal() as db:
        res = compliance.run(db, db.get(FundingRequest, 1), user_id=1)
    assert [f["rule_code"] for f in res["flags"]] == ["UPAC-FOOD-CAP"]
    assert res["flags"][0]["source"] == "rules"


def test_agent_outage_falls_back_to_rules(env, monkeypatch):
    def boom(*a, **k):
        raise gateway.AIUnavailable("down")
    monkeypatch.setattr(gateway, "run_tools", boom)
    with SessionLocal() as db:
        res = compliance.run(db, db.get(FundingRequest, 1), user_id=1)
    assert res["mode"] == "rules" and "unavailable" in res["summary"]


def test_rule_thresholds_are_data(env):
    with SessionLocal() as db:
        req = db.get(FundingRequest, 1)
        rules = RuleRepository(db).active()
        assert any(h.rule.code == "UPAC-FOOD-CAP" for h in check_request(req, rules, date.today()))
        RuleRepository(db).by_code("UPAC-FOOD-CAP").threshold_cents = 200000   # UPAC raises the cap
        assert not any(h.rule.code == "UPAC-FOOD-CAP" for h in check_request(req, rules, date.today()))


def test_scrub_removes_emails_and_names():
    out = gateway.scrub("Ask priya.patel@psu.edu or Priya Patel", ["Priya Patel"])
    assert "@" not in out and "Priya" not in out
