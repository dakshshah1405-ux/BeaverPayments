# ClubLedger project docs

ClubLedger is my CMPSC 320 (Penn State, Fall 2026, Dr. Irish Singh) solo project: a web app that helps student org treasurers with semester budgets, UPAC funding requests, reimbursements, approvals and the year-end handoff. It is a multi-agent system: an Orchestrator Agent routes requests to a Planner, Receipt, Compliance or Audit Agent. Agents only suggest, a person approves, and every decision is logged.

## Which doc wins

If two docs disagree, the newer one is correct:

1. `docs/05_Architecture_Design.md` (Oct 30): newest. Deployment, packages, layers, MVC flow, class and sequence diagrams for UC-01 to UC-07.
2. `docs/04_Requirements_Document.md` (Oct 27): requirements FR-01 to FR-15, quality attributes, use cases, data model.
3. `docs/00_Proposal_Presentation.md`: the presentation after the agent redesign (features, tech stack, APIs, risks, demo plan).
4. `docs/03_GoalModel_UseCases.md` and `docs/02_Scenarios.md`: earlier homework. Mostly from before agents were added.
5. `docs/01_Proposal.md`: the first proposal. It was written **before** agents were added, so ignore anything that conflicts with the above.

## Stack (from the docs)

React + TypeScript + Vite, FastAPI (Python), SQLAlchemy, PostgreSQL + pgvector, S3 for receipts, LangGraph agents on the Claude API with tool use, Microsoft OAuth sign-in, SendGrid email, Docker Compose, pytest and Playwright.

## Folders

- `docs/`: everything as Markdown (use these)
- `assets/`: diagrams pulled from the docs, plus the logo
- `originals/`: the submitted .docx/.pdf files, for reference only
