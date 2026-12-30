# Beaver Payments

*Submitted as ClubLedger for CMPSC 320, Fall 2026.*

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

The version handed in for the class is tagged `class-final` (`git checkout class-final`).

## SASA money tracking

Added after the class for SASA's own bookkeeping:

- **Event tags.** The treasurer adds events (Diwali, Garba Night, Formal, socials, tournaments) under
  Settings, with an optional budget per event. Reimbursements and vendor bills pick an event from a dropdown,
  or "General", or "Other" with a typed name. Typed names show up under Settings to turn into a tag.
- **Funding and payment.** Each expense is paid for by UPAC or by club funds. Once approved, the treasurer
  marks it paid from the ASA account or the bank account (UPAC-funded items are paid by UPAC).
- **Vendor bills.** Officers enter money owed to vendors (amount, event, due date, invoice). Vendor bills go
  through the same approval queue as reimbursements.
- **Approvals.** The treasurer's approval is final. The adviser step for large expenses is a switch under
  Settings (off for SASA). Nobody approves their own reimbursement: an officer approves the treasurer's.
- **Events and Ledger pages.** Each event has an income and spending sheet: revenue (tickets, sponsors...),
  spending split into UPAC and club funds (from ASA or bank), and net to the club. The Ledger lists every
  transaction with filters and exports CSV.

## Database changes (migrations)

The schema is managed with Alembic (`backend/alembic/versions`). The API upgrades the database on startup, and
so does `python -m app.migrate`; existing data is kept. After changing `app/models.py`:

```bash
cd backend
.venv/Scripts/python -m alembic revision --autogenerate -m "what changed"   # review the file it writes
.venv/Scripts/python -m app.migrate
```

To start a real, empty club database (no demo data), instead of `app.seed`:

```bash
.venv/Scripts/python -m app.setup_org --treasurer-name "Your Name" --treasurer-email you@psu.edu
```

`python -m app.seed` wipes the database and loads demo data; don't run it on real data.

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
                                                          # screenshots go to report/screenshots; set SHOTS_DIR to send them elsewhere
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
backend/app/setup_org.py  empty real club (treasurer + UPAC rules, no demo data)
backend/alembic/          database migrations
frontend/src/pages/       React pages
e2e/                      Playwright system tests
clubledger-docs/          requirements, architecture and other course documents (Markdown)
report/                   final report builder and screenshots
```

UPAC rules are summarized from the UPAC Requestor Handbook (https://upac.psu.edu/handbook). Beaver Payments' checks
are advisory and are not an official UPAC decision.
