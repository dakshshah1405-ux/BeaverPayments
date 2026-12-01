# ClubLedger

Project docs live in `clubledger-docs/`. Read `clubledger-docs/README.md` first: it says which document wins
when two disagree (architecture > requirements > presentation > older homework).

- Backend: FastAPI + SQLAlchemy in `backend/app` (routers -> services -> repositories). Tests: `cd backend && .venv/Scripts/python -m pytest -q`.
- Frontend: React + TypeScript + Vite in `frontend/`. Type-check: `npx tsc -b`.
- System tests: Playwright in `e2e/` (Edge channel; run from PowerShell, needs API on :8000 and web on :5173).
- Final report: edit `report/report_content.py`, run `python -I report/build_report.py`, then `report/render_check.ps1`.

Rules for agent code:
- All Claude calls go through `backend/app/agents/gateway.py`.
- Agents get read-only tools only; they never approve, pay or delete. Every suggestion gets a DecisionLog entry when a person decides.
- Compliance flags must cite a stored rule and an existing handbook section; anything else is a question.
- Never commit `backend/.env`.
