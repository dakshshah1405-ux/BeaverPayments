# ClubLedger

A web app that helps Penn State student organizations manage semester budgets, UPAC funding requests,
reimbursements and approvals, with AI agents that do the paperwork while a person approves every decision.
CMPSC 320 project, Fall 2026.

- **Compliance Agent** checks a funding request against stored UPAC rules and cites the handbook section for every flag.
- **Receipt Agent** reads a receipt photo or PDF and fills in store, date and total; the member confirms.
- **Planner Agent** drafts a semester budget from last year's spending; the treasurer accepts, edits or rejects each line.
- **Audit Agent** flags duplicate receipts and over-budget lines and explains them.
- **AI Assistant** answers questions about the budget, reimbursements, requests and UPAC rules using read-only
  lookup tools picked by role, and can run the agents above. With the AI off, a LangGraph keyword router takes over.

Agents have read-only tools. They cannot approve, pay or delete anything; every suggestion and human decision
goes to the Decision Log. Without an API key the app runs in degraded mode (basic rule checks, manual entry).

## Run it (development, no Docker)

```bash
# API (Python 3.12+)
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # macOS/Linux: .venv/bin/pip
cp .env.example .env            # add ANTHROPIC_API_KEY to enable the agents
.venv/Scripts/python -m app.seed
.venv/Scripts/python -m uvicorn app.main:app --port 8000 --reload

# Web app (Node 20+), in a second terminal
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

Sign in on the login page by picking a demo account (treasurer, officer, member, adviser).

## Run it with Docker Compose

```bash
cp backend/.env.example backend/.env
docker compose up --build
docker compose exec api python -m app.seed
# http://localhost:8080
```

Uses PostgreSQL (`pgvector/pgvector:pg16`). Not yet tested end to end; the development setup above uses SQLite.

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest -q          # unit + API tests, AI turned off
cd e2e && npm install && npx playwright test              # system tests TS-01..TS-07 (needs both servers running; uses installed Edge)
cd backend && .venv/Scripts/python -m tests.eval_compliance   # Compliance Agent eval, calls the real API
```

## Models

Set per agent in `backend/.env`: Receipt defaults to `claude-haiku-5-5`; the AI Assistant, Compliance, Planner
and Audit default to `claude-sonnet-5-5`. Any of them can be switched (e.g. `MODEL_COMPLIANCE=claude-opus-5-5`)
without code changes.

## Layout

```
backend/app/api/          controllers (FastAPI routers)
backend/app/services/     business logic per use case
backend/app/repositories.py  data access objects
backend/app/agents/       gateway (all Claude calls), compliance, receipt, planner, audit, orchestrator
backend/app/rules/        deterministic UPAC rule engine
backend/app/seed.py       demo data, UPAC rules and handbook sections
frontend/src/pages/       React pages
e2e/                      Playwright system tests
clubledger-docs/          requirements, architecture and other course documents (Markdown)
report/                   final report builder and screenshots
```

UPAC rules are summarized from the UPAC Requestor Handbook (https://upac.psu.edu/handbook). ClubLedger's checks
are advisory and are not an official UPAC decision.
