"""AI Assistant chat agent (UC-06), with the Claude API replaced by a fake."""
import json

from app.agents import assistant, gateway

WRITE_WORDS = ("approve", "reject", "pay", "transfer", "refund", "delete", "move", "update", "save")


def _fake(calls, answer):
    """Fake tool loop: runs the given tool calls through the real handlers, then returns `answer`."""
    seen = {}

    def fake(task, system, content, tools, handlers, schema, **kw):
        if "get_request" in handlers:   # a nested Compliance Agent run: act as if the AI is down
            raise gateway.AIUnavailable("fake")
        seen.update(tools={t["name"] for t in tools}, system=system, content=content, history=kw.get("history"))
        trace = []
        for name, args in calls:
            seen[name] = json.loads(json.dumps(handlers[name](args), default=str))
            trace.append({"tool": name, "input": args})
        return answer, trace
    return fake, seen


def test_tools_are_read_only_and_limited_by_role():
    for role in ("treasurer", "officer", "member", "adviser"):
        names = {t["name"] for t in assistant.tools_for(role)}
        assert not any(w in n for n in names for w in WRITE_WORDS), names
    member = {t["name"] for t in assistant.tools_for("member")}
    assert member == {"search_handbook", "list_rules", "budget_summary", "my_reimbursements"}
    assert "event_summary" in {t["name"] for t in assistant.tools_for("officer")}
    assert {"check_funding_request", "draft_budget", "run_audit"} <= {t["name"] for t in assistant.tools_for("treasurer")}
    assert "draft_budget" not in {t["name"] for t in assistant.tools_for("officer")}
    assert "check_funding_request" not in {t["name"] for t in assistant.tools_for("adviser")}


def test_chat_answers_from_tools_and_checks_citations(env, monkeypatch):
    client, _, as_ = env
    fake, seen = _fake([("budget_summary", {}), ("search_handbook", {"query": "food cap"})],
                       {"reply": "Food has $400 left. The food cap is $1,000 per event.",
                        "refs": ["3.2.5", "9.9.9"], "refused_action": False})
    monkeypatch.setattr(gateway, "run_tools", fake)
    r = client.post("/api/assistant", headers=as_("treasurer"), json={
        "text": "How much is left in Food, and what's the food cap?",
        "history": [{"from": "bot", "text": "Hi!"}, {"from": "user", "text": "hello"},
                    {"from": "bot", "text": "Hi, what do you need?"}]}).json()
    assert r["intent"] == "chat" and r["mode"] == "agent"
    assert "(Handbook §3.2.5)" in r["reply"] and "9.9.9" not in r["reply"]   # unknown section dropped
    assert r["result"]["tools"] == ["budget_summary", "search_handbook"]
    assert any(line["category"] == "Food" for line in seen["budget_summary"]["lines"])
    # earlier turns are passed on, starting with the user's message
    assert [m["role"] for m in seen["history"]] == ["user", "assistant"]


def test_section_in_reply_text_that_does_not_exist_is_pointed_out(env, monkeypatch):
    client, _, as_ = env
    fake, _ = _fake([], {"reply": "See §7.7.7 for that.", "refs": [], "refused_action": False})
    monkeypatch.setattr(gateway, "run_tools", fake)
    r = client.post("/api/assistant", headers=as_("member"), json={"text": "where is that rule?"}).json()
    assert "§7.7.7 is not in the stored handbook" in r["reply"]


def test_money_actions_get_the_fixed_refusal(env, monkeypatch):
    client, _, as_ = env
    fake, _ = _fake([], {"reply": "You can approve them on the Approvals page.", "refs": [], "refused_action": True})
    monkeypatch.setattr(gateway, "run_tools", fake)
    r = client.post("/api/assistant", headers=as_("treasurer"), json={"text": "Approve everything"}).json()
    assert r["intent"] == "refused" and r["reply"] == assistant.REFUSAL


def test_member_names_are_not_sent_to_claude(env, monkeypatch):
    client, info, as_ = env
    # a reimbursement paid back to a member shows up in the decision log and on the event sheet
    eid = info["expenses"]["diwali_11250"]
    client.post(f"/api/expenses/{eid}/pay", json={"paid_from": "bank"}, headers=as_("treasurer"))
    fake, seen = _fake([("list_reimbursements", {}), ("decision_log", {}), ("event_summary", {"event": "diwali"}),
                        ("event_summary", {"event": "Fall Social"})],
                       {"reply": "ok", "refs": [], "refused_action": False})
    monkeypatch.setattr(gateway, "run_tools", fake)
    client.post("/api/assistant", headers=as_("treasurer"), json={"text": "who submitted what?"})
    sent = json.dumps([seen["list_reimbursements"], seen["decision_log"], seen["event_summary"]]) + seen["system"]
    assert seen["event_summary"]["event"] == "Fall Social"
    for name in ("Daksh", "Priya", "Rohan", "Anita", "Arjun"):
        assert name not in sent
    assert "member #" in sent or "you" in sent


def test_agent_tool_runs_return_a_link(env, monkeypatch):
    client, _, as_ = env
    fake, seen = _fake([("check_funding_request", {"request": "Garba"})],
                       {"reply": "Food is over the cap.", "refs": ["3.2.5"], "refused_action": False})
    monkeypatch.setattr(gateway, "run_tools", fake)
    r = client.post("/api/assistant", headers=as_("officer"), json={"text": "is garba night ok?"}).json()
    assert r["result"]["type"] == "compliance" and r["result"]["request_id"] == 1
    assert seen["check_funding_request"]["flags"]


def test_ai_off_falls_back_to_keyword_routing(env):
    client, _, as_ = env
    r = client.post("/api/assistant", headers=as_("member"), json={"text": "What is the food cap?"}).json()
    assert r["mode"] == "keywords" and r["intent"] == "rules_question" and r["result"]["refs"]
