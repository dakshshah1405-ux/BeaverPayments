# ClubLedger Proposal Presentation (agent version)

Slide text plus what I said for each slide. This is the redesigned deck after feedback to add AI agents.

## Slide 1: cover

- CMPSC 320 Project Proposal
- ClubLedger
- Using AI agents to help student orgs with budgets and UPAC funding
- Daksh (dms8380), individual project
- Instructor: Dr. Irish Singh · Fall 2026

**Speaker notes:** Hi, I'm Daksh, and I'm doing this project solo. It's called ClubLedger. It's a web app that uses AI agents to help student orgs handle budgets, UPAC funding requests and reimbursements. The agents do the boring paperwork, but the treasurer still signs off on everything.

## Slide 2: problem

- Problem & goal
- Club money is tracked across spreadsheets, emails and PDFs
- Penn State has over 1,000 student organizations, and each treasurer plans budgets, requests UPAC funding, and tracks receipts mostly by hand.
- Small mistakes lead to denied requests, unpaid reimbursements, and lost records when officers change every year.
- My personal experiences as the treasurer of PSU SASA
- Objectives
- One shared workspace per organization
- Live view of allocated vs. spent per line item
- Check funding requests against UPAC rules before submitting
- Audit-ready exports and an easy officer handoff
- Let AI agents do the repetitive stuff, with a person approving

**Speaker notes:** So I'm SASA's treasurer, and this is basically my life every semester. The budget is in a spreadsheet, receipts come in over text and email, and the UPAC rules are in this long handbook. If you miss one rule the request gets denied, or someone doesn't get paid back. And officers change every year, so a lot of this just gets lost. Those are my goals on the right. The last one is the new part: agents handle the repetitive work, but a person still approves it.

## Slide 3: features

- Proposed solution
- Five features, each with an agent
- Semester budgets
- Planner Agent suggests line items based on last year
- Funding request check
- Compliance Agent checks it against UPAC rules
- Reimbursements
- Receipt Agent reads the receipt and fills in the form
- Approvals
- Treasurer and adviser approve. Agents can't move money
- Audit & handoff
- Audit Agent catches mistakes and writes notes for next year
- Expected outcome
- A working app with 4 agents and 10+ UPAC rules, tested with 2 or 3 clubs. Nothing gets approved without a person.

**Speaker notes:** Here are the five features, and each one has an agent behind it. The planner suggests a budget based on what we spent last year. The compliance agent checks a funding request against the UPAC rules and shows you which part of the handbook it's using. The receipt agent reads a receipt photo and fills in the form so members don't have to. Approvals are still done by people, the agents can't move any money. And at the end of the year the audit agent catches mistakes and writes up notes for the next treasurer.

## Slide 4: agents

- Multi-agent design
- How the agents work together
- User request
- "Check my Garba Night request"
- Orchestrator Agent
- Decides which agent should handle it
- What agents can use
- The ClubLedger API, the database, the UPAC handbook
- Planner Agent
- Suggests a budget using last year's events and spending
- Receipt Agent
- Reads a receipt photo and pulls out the store, date and total
- Compliance Agent
- Checks a request against UPAC rules and points to the handbook
- Audit Agent
- Looks for duplicates and overspending, writes notes for next year
- Human in the loop
- Agents only make suggestions. The treasurer accepts, edits or rejects them, and each decision gets logged.

**Speaker notes:** This is the main part of the project. You ask ClubLedger for something, like checking my Garba Night request, and the orchestrator agent figures out which agent should handle it. There are four of them: a planner for budgets, a receipt agent, a compliance agent for the UPAC rules, and an audit agent. They all use the same stuff, my API, the database and the UPAC handbook. The big rule is that agents only suggest things. The treasurer still accepts, edits or rejects, and that gets logged.

## Slide 5: similar

- Similar apps & inspiration
- Existing tools each solve one piece
- App | What it does well | What it misses for clubs
- Expensify | Receipt scanning and expense reports | Paid, made for companies, no UPAC rules
- Ramp | Auto-checks spending against policies | Corporate cards only, not student orgs
- Splitwise | Easy shared expenses | No approvals, budgets or audit trail
- Google Sheets | Free, what most treasurers use now | No rule checks, receipts kept elsewhere

**Speaker notes:** I looked at what's already out there. Expensify is good for receipts but it's paid and meant for companies. Ramp checks spending against company policies, which is close to what I want, but it only works with their corporate cards. Splitwise has no approvals, and Google Sheets is what most of us use now, with no checks at all. So ClubLedger kind of combines the good parts and builds them around UPAC.

## Slide 6: pages

- Pages & user flow
- 8 pages
- Pages
- Login
- Dashboard
- Budget
- Funding request
- Reimbursements
- Approvals
- Reports & handoff
- AI Assistant
- User flow by role (orange = agent step)
- Treasurer
- Budget
- Agent draft
- Request
- Agent check
- Approve & export
- Member
- Reimbursements
- Upload receipt
- Agent fills form
- Track status
- Adviser
- Approvals
- Audit Agent flags
- Approve or reject

**Speaker notes:** There are eight pages, including an AI Assistant page where you can just type what you need. The orange boxes are where an agent does the work. For the treasurer, the agent drafts the budget and checks the request before it gets exported. For members, they upload a receipt and the agent fills in the form. The adviser just sees whatever the audit agent flagged and approves or rejects.

## Slide 7: tech

- Technology plan & feasibility
- Tech Stack
- Layer | Tools
- Frontend | React, TypeScript, Vite
- Backend | Python, FastAPI, SQLAlchemy, Pydantic
- Data | PostgreSQL, S3-compatible storage for receipts
- AI agents | Claude API (tool calling), LangGraph for the agents, pgvector to search the UPAC handbook
- Security | OAuth 2.0 sign-in, role-based access control, HTTPS
- Testing & DevOps | pytest, Playwright, Docker, GitHub Actions, test cases for each agent
- Process | Agile sprints, plus an AI coding agent to help with code and tests

**Speaker notes:** Most of the stack is pretty standard. React on the frontend, FastAPI and Postgres on the backend. The orange row is the agent part. The agents run on the Claude API and use tool calling, so they go through my API instead of touching the database. LangGraph passes tasks between them, and pgvector lets the compliance agent search the handbook. I'll also keep test cases for each agent so I know if one starts acting weird.

## Slide 8: apis

- External APIs
- Four outside services
- API | Used for | Fallback
- Microsoft identity platform (OAuth 2.0) | Sign in with a Penn State Microsoft account | Google sign-in or email login
- AWS S3 API | Storing receipt photos and PDFs | MinIO on the same server
- SendGrid email API | Approval and deadline emails | In-app notifications only
- Anthropic Claude API (tool use) | Runs the agents and reads receipt photos | Basic rule checks and typing it in

**Speaker notes:** These are the four outside services. Microsoft sign-in so people can use their Penn State login, S3 for the receipt files, SendGrid for emails, and the Claude API to run the agents. Each one has a backup. If the AI goes down, the app still works, you just get basic rule checks and type things in yourself.

## Slide 9: challenges

- Expected challenges & solutions
- Four risks I'm planning around
- Challenge | Plan | Risk
- Agent makes up a UPAC rule | It has to cite the handbook section, or it can't flag anything | High
- Agent acts on its own | Agents only suggest, a person has to approve anything with money | Medium
- Working solo with a big scope | Build the must-have agents first, keep a buffer week before Nov 20 | Medium
- Private data sent to the AI | Never store or send bank or card numbers, role checks everywhere | Low

**Speaker notes:** The biggest risk with agents is that they make stuff up, like a UPAC rule that doesn't exist. So the compliance agent has to point to the actual handbook section, or it can't flag anything. Second, agents shouldn't do things on their own, so anything involving money needs a person to approve it. Third, I'm doing this alone, so I'm building the must-have agents first and leaving a buffer week. And last, I'm never storing or sending bank or card numbers.

## Slide 10: demo

- Diagram & demo plan
- How it fits together
- Users
- Treasurer, members, adviser
- Web client
- React + TypeScript
- REST API
- FastAPI, roles, audit log
- Agent layer
- Orchestrator + 4 agents
- PostgreSQL + S3
- Data, receipts, handbook
- Demo walkthrough
- Step 1
- Planner drafts a budget
- Step 2
- I ask it to check a request
- Step 3
- It flags a broken rule, I fix it
- Step 4
- Receipt Agent reads a receipt
- Step 5
- Approve it and export the report
- ClubLedger

**Speaker notes:** Here's how it all fits together. People use the React app, which talks to my FastAPI backend. The backend checks roles, logs everything, and hands agent tasks over to the agent layer. Everything is stored in Postgres and S3. For the demo, the planner drafts a budget, then I ask it to check a funding request. I'll break a rule on purpose so you can see it get flagged with the handbook section, then fix it. After that the receipt agent reads a receipt, and I approve it and export the report.

## Slide 11: refs

- References
- Sources and tools
- Penn State Student Affairs, "Associated Student Activities (ASA)." studentaffairs.psu.edu/node/519506
- University Park Allocation Committee, "UPAC Requestor Handbook." upac.psu.edu/handbook
- I. Sommerville, Software Engineering, 10th ed., Pearson, 2016.
- K. Schwaber and J. Sutherland, "The Scrum Guide," 2020. scrumguides.org
- FastAPI documentation. fastapi.tiangolo.com
- React documentation. react.dev
- Microsoft identity platform docs. learn.microsoft.com
- Expensify, Ramp and Splitwise product pages
- Anthropic tool use docs. docs.anthropic.com
- LangGraph docs. langchain-ai.github.io

**Speaker notes:** These are my sources, mostly the ASA and UPAC pages for the rules, the textbook and Scrum guide, and the docs for the tools I'm using. Thanks, happy to take questions.
