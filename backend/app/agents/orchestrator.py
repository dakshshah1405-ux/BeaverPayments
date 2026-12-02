"""Orchestrator for the AI Assistant (FR-13, UC-06), built as a LangGraph graph:

    chat --(answered)--> END
      \\--(AI unavailable)--> keywords -> role_gate -> compliance | handbook | planner | audit | reply -> END

chat is the AI Assistant agent (assistant.py): one conversational agent with read-only tools picked
by role in code. When the AI is off or failing, a keyword router with the same role limits takes over
so the page still works (QA-AV-01). Either way nothing can approve, pay or delete (QA-SE-02)."""
import re
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from ..models import Organization
from ..repositories import HandbookRepository, RequestRepository
from . import assistant, audit, compliance, gateway, planner
from .base import finish, start_task

ALLOWED = {
    "check_request": {"treasurer", "officer"},
    "rules_question": {"treasurer", "officer", "member", "adviser"},
    "plan_budget": {"treasurer"},
    "audit": {"treasurer", "officer", "adviser"},
}


class State(TypedDict, total=False):
    text: str
    history: list
    role: str
    org_id: int
    user_id: int
    db: Any
    task: Any
    intent: str
    target: str | None
    mode: str
    reply: str
    result: dict | None
    error: str


def keyword_intent(text: str) -> tuple[str, str | None]:
    t = text.lower()
    if re.search(r"\b(approve|reject|pay|transfer|refund|delete|reimburse me)\b", t):
        return "money_action", None
    if re.search(r"\b(check|validate|review)\b.*\brequest\b", t):
        m = re.search(r"check (?:my |the )?(.+?) request", t)
        return "check_request", m.group(1) if m else None
    if re.search(r"\bbudget\b", t) and re.search(r"\b(draft|plan|suggest|make|create)\b", t):
        return "plan_budget", None
    if re.search(r"\b(duplicate|audit|overspen|over budget)\b", t):
        return "audit", None
    if "receipt" in t:
        return "read_receipt", None
    if re.search(r"\b(upac|rule|rules|cap|limit|limits|allowed|deadline|fund|funds|how much)\b", t):
        return "rules_question", None
    return "unclear", None


def chat(state: State) -> State:
    db = state["db"]
    org = db.get(Organization, state["org_id"])
    try:
        out = assistant.chat(db, state["task"], state["org_id"], org.name if org else "the organization",
                             state["user_id"], state["role"], state["text"], state.get("history"))
        return {"intent": out["intent"], "mode": "agent", "reply": out["reply"], "result": out["result"]}
    except gateway.AIUnavailable as e:
        return {"mode": "keywords", "error": str(e)}


def after_chat(state: State) -> str:
    return END if state.get("mode") == "agent" else "keywords"


def keywords(state: State) -> State:
    intent, target = keyword_intent(state["text"])
    return {"intent": intent, "target": target}


def role_gate(state: State) -> State:
    intent = state["intent"]
    if intent == "money_action":
        return {"reply": assistant.REFUSAL}
    if intent == "unclear":
        return {"reply": "The AI is offline, so I can only handle simple requests right now, for example: "
                         "\"Check my Garba Night request\" or \"What is the food cap?\""}
    if intent == "read_receipt":
        return {"reply": "To have a receipt read, open Reimbursements and upload the photo. The Receipt Agent "
                         "fills in the form and you confirm it."}
    if state["role"] not in ALLOWED.get(intent, set()):
        return {"reply": f"Your role ({state['role']}) can't do that. Ask your treasurer."}
    return {}


def after_gate(state: State) -> str:
    if state.get("reply"):
        return END
    return state["intent"]


def run_compliance(state: State) -> State:
    db = state["db"]
    repo = RequestRepository(db)
    req = repo.find_by_name(state["org_id"], state["target"]) if state.get("target") else None
    if req is None:
        reqs = repo.list(state["org_id"])
        req = reqs[0] if len(reqs) == 1 else None
    if req is None:
        names = ", ".join(r.event_name for r in repo.list(state["org_id"])[:5]) or "none yet"
        return {"reply": f"Which funding request should I check? Your requests: {names}."}
    from ..services.requests import RequestService  # avoid import cycle
    res = RequestService(db).validate(state["org_id"], req.id, state["user_id"], run_agent=compliance.run)
    v = sum(1 for f in res["flags"] if f["kind"] == "violation")
    q = sum(1 for f in res["flags"] if f["kind"] == "question")
    return {"result": {"type": "compliance", "request_id": req.id, **res},
            "reply": f"I checked \"{req.event_name}\": {v} rule problem(s) and {q} question(s). {res['summary']} "
                     f"Open the request to accept, fix or dismiss each flag."}


def run_handbook(state: State) -> State:
    hits = HandbookRepository(state["db"]).search(state["text"], limit=3)
    if not hits:
        return {"reply": "I couldn't find that in the stored handbook sections. Check upac.psu.edu/handbook."}
    found = "; ".join(f"§{s.ref} {s.title}" for s in hits)
    return {"result": {"type": "chat", "refs": [s.ref for s in hits], "tools": ["search_handbook"]},
            "reply": f"The AI is offline, so I can only point you to handbook sections that match: {found}."}


def run_planner(state: State) -> State:
    semester = state.get("target") or "Spring 2027"
    res = planner.run(state["db"], state["org_id"], state["user_id"], semester)
    lines = "; ".join(f"{s['category']} ${s['amount']:,.0f}" for s in res["suggestions"]) or "no lines"
    return {"result": {"type": "planner", "semester": semester, **res},
            "reply": f"Draft for {semester}: {lines}. Open Budget > New Budget to review and save it."}


def run_audit(state: State) -> State:
    res = audit.run(state["db"], state["org_id"], state["user_id"])
    return {"result": {"type": "audit", **res}, "reply": res["text"]}


def build_graph():
    g = StateGraph(State)
    nodes = {"check_request": run_compliance, "rules_question": run_handbook, "plan_budget": run_planner,
             "audit": run_audit}
    g.add_node("chat", chat)
    g.add_node("keywords", keywords)
    g.add_node("role_gate", role_gate)
    for name, fn in nodes.items():
        g.add_node(name, fn)
        g.add_edge(name, END)
    g.add_edge(START, "chat")
    g.add_conditional_edges("chat", after_chat, ["keywords", END])
    g.add_edge("keywords", "role_gate")
    g.add_conditional_edges("role_gate", after_gate, list(nodes) + [END])
    return g.compile()


GRAPH = build_graph()


def run(db: Session, org_id: int, user_id: int, role: str, text: str, history: list | None = None) -> dict:
    task = start_task(db, org_id, user_id, "orchestrator", {"text": gateway.scrub(text)})
    out = GRAPH.invoke({"text": text, "history": history or [], "role": role, "org_id": org_id,
                        "user_id": user_id, "db": db, "task": task})
    if out.get("mode") == "agent":
        finish(task)
    else:
        finish(task, "degraded", out.get("error"))
    return {"intent": out.get("intent"), "mode": out.get("mode"), "reply": out.get("reply", ""),
            "result": out.get("result")}
