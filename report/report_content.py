"""Text for the parts of the Final Report that are new (not copied from the 04/05 docs).

Block kinds used by build_report.render():
  ("h2"|"h3"|"h4", text), ("p", text), ("li", text), ("lib", (bold_lead, text)),
  ("code", text), ("table", ((col1, col2), [(a, b), ...])), ("caption", text),
  ("img", (path, width_inches))

Anything marked [UPDATE] must be replaced with real results before submitting.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHOTS = ROOT / "screenshots"

VERSION = "1.4v"
DATE = "12/04/2026"
REVISION_ROWS = [
    ("V1.3", "11/30/2026",
     "Final report. Combines the requirements and architecture documents and adds the implementation, "
     "changes in design, test results and conclusion."),
    ("V1.4", "12/04/2026",
     "Updated final report. Project renamed from ClubLedger to BeaverPayments (older diagrams still show the old "
     "name). UC-05 and UC-07 built, the adviser reminder from UC-04 added, the AI Assistant changed to a chat agent "
     "(Problem #7), 10 cases added to the Compliance Agent evaluation, and test results updated."),
]

OBJECTIVES = [
    "Provide one place for each organization to manage its budgets, funding requests, receipts and approvals.",
    "Check UPAC funding requests before they are submitted, with every flag citing the handbook section it comes from.",
    "Make reimbursements faster for members by letting the Receipt Agent fill in the form from a photo.",
    "Make it easy to hand over records to the next treasurer at the end of the year.",
    "Make sure a person approves every AI suggestion. Agents cannot approve or move money, and all suggestions and decisions are logged.",
]

DESCRIPTION_EXTRA = [
    "This final report brings together the requirements (Section 2), the architecture design (Section 3), "
    "the implementation and the changes made while building it (Section 4), the test results (Section 5) "
    "and the conclusion (Section 6).",
]

EXTRA_TERMS = [
    ("ASA", "Associated Student Activities. The Penn State office that holds the bank accounts of recognized student organizations at University Park. [1]"),
    ("Line Item", "One category in a budget, like food or venue, with a planned dollar amount."),
    ("Policy Rule", "A UPAC funding rule (a cap, a deadline or a required document) stored as data so the system can check requests against it."),
    ("Human in the Loop", "The rule that agents only suggest. A person accepts, edits or rejects every suggestion before anything changes."),
    ("Decision Log", "A record of every agent suggestion and the human decision made on it, with who decided, when and why."),
    ("RBAC", "Role-based access control. What a user can do depends on their role: treasurer, officer, member or adviser."),
    ("KAOS", "A goal-oriented requirements method that breaks high-level goals into requirements and assigns each one to an agent. [4]"),
]

# ------------------------------------------------------------------ Section 4
CITATION_CODE = (
    "for f in result['flags']:\n"
    "    rule = by_code.get(f['rule_code'])\n"
    "    ref_ok = f['handbook_ref'] and handbook.by_ref(f['handbook_ref'])\n"
    "    if f['kind'] == 'violation' and not (rule and ref_ok):\n"
    "        f['kind'] = 'question'   # no valid citation -> can't be a flag\n"
    "...\n"
    "for hit in check_request(req, rules):   # deterministic safety net\n"
    "    if not already_reported(hit):\n"
    "        flags.append(hit)"
)

GATEWAY_CODE = (
    "try:\n"
    "    resp = client().beta.messages.create(model=model, betas=BETAS,\n"
    "                                         fallbacks='default', **kwargs)\n"
    "except (RateLimitError, APIConnectionError, InternalServerError) as e:\n"
    "    raise AIUnavailable(...)   # callers switch to rule checks / manual entry"
)

IMPLEMENTATION = [
    ("h1", "Implementation Phase"),
    ("h2", "Implementation Analysis and Changes"),
    ("p", "In this section, the implementation is compared with the architecture design from Section 3. It explains the "
          "problems found while building ClubLedger that were not visible during design, and how each one was solved."),
    ("h3", "Implementation Problems"),
    ("h4", "Problem #1: No embeddings service for the handbook search"),
    ("p", "The design planned to search the UPAC handbook with pgvector. pgvector stores text embeddings, but the Claude API "
          "does not create embeddings, so a second AI provider or a local embedding model would have been needed. "
          "Solution: the Compliance Agent's search_handbook tool uses PostgreSQL full-text search (and a keyword score on "
          "SQLite during development). The handbook has only a few dozen sections and the agent can try several search terms "
          "in one run, so keyword search is enough. pgvector can be added later behind the same tool without changing the agent."),
    ("h4", "Problem #2: \"Every flag cites the handbook\" had no way to be checked"),
    ("p", "QA-US-02 requires that 100% of flags have a citation, and UC-02 says a possible problem without a handbook section "
          "should be a question, not a flag. The design did not say who checks this. A language model can return a citation "
          "that looks right but does not exist. Solution: every flag the agent returns is checked in code. A violation must name "
          "a rule code stored in the PolicyRule table and a handbook section stored in the HandbookSection table; otherwise "
          "it is turned into a question. A unit test feeds the agent's checker a made-up rule ('UPAC-MADE-UP', section 9.9.9) "
          "and confirms it becomes a question."),
    ("code", CITATION_CODE),
    ("h4", "Problem #3: The same rule was flagged twice"),
    ("p", "The deterministic rule engine runs next to the Compliance Agent so a stored rule is never missed. A unit test showed "
          "the food-cap problem appearing twice: once from the agent (about the whole request) and once from the rule engine "
          "(about the food item). Solution: an engine result is skipped when the agent already reported the same rule for the "
          "same item, or when either flag is about the whole request."),
    ("h4", "Problem #4: A new budget replaced the current semester"),
    ("p", "The class diagram gives Budget a status but the design never defined the values. When the treasurer created next "
          "semester's budget, it was marked active, so new reimbursements were charged to the future semester. The Playwright "
          "system test for UC-03 found this because the Marketing line could not be found. Solution: a new budget is saved as "
          "'planned'; only the current semester's budget is 'active', and expenses are charged to that one. A regression test "
          "was added."),
    ("h4", "Problem #5: Penn State Microsoft sign-in needs IT approval"),
    ("p", "Signing in with a Penn State Microsoft account needs an app registration in the university's Entra ID tenant, which "
          "a class project cannot get quickly. Solution: sign-in is behind a setting (AUTH_MODE). For development and the demo, "
          "the login page lets the user pick a seeded account. Every endpoint still uses the same role check, so switching to "
          "Microsoft OAuth later does not change the rest of the code."),

    ("h4", "Problem #6: The design had no read-only role"),
    ("p", "UC-05 says the old treasurer 'becomes read-only' after the handoff, but the class diagram only has the four roles "
          "treasurer, officer, member and adviser, and every one of them can change something. Solution: a fifth role, 'viewer', "
          "was added. The role check lets a viewer make GET requests to the pages a member can see and refuses everything else "
          "with HTTP 403, so the former treasurer can still look up last year's records but cannot approve, submit or invite."),

    ("h4", "Problem #7: The AI Assistant could only do a fixed list of jobs"),
    ("p", "The design's Orchestrator sorted every message into one of a few jobs (check a request, draft a budget, run an "
          "audit, refuse a money action) and sent it to that agent. When the app was used, a general question such as "
          "'How much does UPAC give for speakers?' fit none of them, so it was sent to the request check and the user got a "
          "report on Garba Night instead of an answer. Questions like 'How much is left in Food?' could not be answered at all. "
          "Solution: the AI Assistant became one chat agent that decides which lookups it needs. Its tools are all read-only: "
          "the budget for any semester, the user's reimbursements, all reimbursements, funding requests, the Decision Log, the "
          "stored rules and the handbook, plus the Compliance, Planner and Audit Agents. The safety rules moved into code: the "
          "tools a person gets are picked from their role (a member's assistant has no tool that shows other people's "
          "reimbursements), a request to approve or pay gets a fixed refusal, handbook sections in an answer are checked "
          "against the stored ones, and people are sent to Claude as 'member #id'. The LangGraph graph is kept: it calls the "
          "chat agent first and falls back to keyword routing when the AI is off. In testing, Claude Haiku 5.5 often answered "
          "without using the tools, so the assistant uses Claude Sonnet 5.5; prompt caching keeps a question at about 2 to 3 "
          "cents."),

    ("h2", "Changes in Design"),
    ("p", "The following changes were made to the design from Section 3 while implementing it:"),
    ("tcaption", "Changes in Design"),
    ("table", (("Design element", "Change and reason"), [
        ("Handbook search (pgvector)", "PostgreSQL full-text search behind the same search_handbook tool (Problem #1). pgvector can be added later behind the same tool."),
        ("One Claude model for all agents", "Each agent has its own model setting. The Receipt Agent uses Claude Haiku 5.5 to keep cost down and the others use Claude Sonnet 5.5 (the AI Assistant moved from Haiku to Sonnet, Problem #7). It can be changed in the .env file."),
        ("Orchestrator Agent", "Replaced by a chat agent with read-only tools picked by role (Problem #7). The LangGraph keyword router is kept for when the AI is off."),
        ("Compliance Agent", "Added a citation check in code and a deterministic rule engine that runs on every validation (Problems #2 and #3)."),
        ("Audit Agent", "Duplicate and over-budget detection is plain code so it is repeatable; Claude only writes the explanation."),
        ("LLM gateway", "All Claude calls go through one module that removes emails and names (QA-PR-01), records token use per AgentTask, and switches the app to degraded mode when the API fails (QA-AV-01)."),
        ("Budget status", "Added 'planned' and 'active' states (Problem #4)."),
        ("Microsoft OAuth sign-in", "Dev login with a role picker; OAuth stays behind a setting (Problem #5)."),
        ("S3 receipt storage", "Receipts are stored on the server's disk through the StorageClient interface; S3 or MinIO can replace it by configuration."),
        ("SendGrid email", "Notifications (invites, the adviser's 5-day reminder, the handoff request and its 7-day reminder) are in-app and written to the audit log; email can be added in the Notifier class when a SendGrid key is available."),
        ("Roles", "Added a read-only 'viewer' role for the former treasurer (Problem #6)."),
        ("Member invites (UC-07)", "Without email or Microsoft sign-in, an invited person appears on the sign-in page and joins the first time they sign in."),
        ("Database", "SQLite for development on a laptop without Docker; Docker Compose with PostgreSQL is provided for deployment (same SQLAlchemy models)."),
    ])),

    ("h2", "Project Implementation"),
    ("p", "ClubLedger was built in the order of the 'Must' requirements: the data model and role checks first, then budgets "
          "and funding requests with the Compliance Agent, then reimbursements with the Receipt Agent, approvals, the AI Assistant "
          "and the Decision Log. The Year-End Handoff (UC-05) and the Members page (UC-07) "
          "were built last. All seven use cases are implemented. One exception path is not: email invites (UC-07), which need "
          "email. There is no scheduler, so the 5-day adviser reminder (UC-04) and the 7-day handoff reminder (UC-05) are "
          "checked when the approval queue or the handoff page is opened; the Approvals page also shows how many days an "
          "expense has waited for the adviser."),
    ("h3", "Server & Database Implementation"),
    ("p", "The server is a FastAPI application organized in the same layers as Figure 5 (layered view): routers (controllers) "
          "receive the request, services hold the use case logic, and repository classes (DAOs) are the only code that queries "
          "the database through SQLAlchemy. The data model follows the high-level class diagram: Organization, User, Membership, "
          "Budget, LineItem, FundingRequest, RequestItem, PolicyRule, HandbookSection, Flag, Expense, Receipt, Approval, AgentTask, "
          "AgentSuggestion, DecisionLog and AuditLog, plus a Handoff table for UC-05. Money is stored as integer cents."),
    ("p", "Every endpoint depends on require_roles(...), which reads the user's Membership and refuses other roles with HTTP 403. "
          "Refused attempts are written to the audit log (QA-SE-01). Approvals check the expense status inside a transaction, and on "
          "PostgreSQL the row is locked with SELECT ... FOR UPDATE, so two officers cannot approve the same expense (UC-04, exception 3). "
          "A treasurer also cannot approve their own reimbursement."),
    ("p", "The UPAC rules are stored as data (13 rules), each with its handbook section number, taken from the UPAC Requestor "
          "Handbook [2]: for example food is funded up to $1,000 per event (Section 3.2.5), requests are due 40 academic days "
          "before the event (3.1.0.1), UPAC funds at most 90% of the program cost (2.2.1), and alcohol, gifts and donations are "
          "not funded (2.4, 3.2.6.3). Changing a cap is a data change, not a code change (QA-SC-01). Funding request packets are "
          "exported as PDF files with ReportLab."),
    ("h3", "Agent Implementation"),
    ("p", "The agents use the Anthropic Python SDK [8]. Each agent is a short Python module with a system prompt, a JSON schema "
          "for its answer (structured outputs) and, for the Compliance Agent and the AI Assistant, a tool loop with read-only "
          "tools (for the Compliance Agent: get_request, list_rules and search_handbook). No agent has a tool that approves, pays or deletes anything (QA-SE-02). Each run is "
          "saved as an AgentTask and each output as an AgentSuggestion; nothing changes until a person accepts it, and that decision "
          "is written to the Decision Log (FR-14)."),
    ("p", "The AI Assistant is a LangGraph graph [9]. Its first step is the chat agent from Problem #7, which gets only the "
          "tools the user's role allows; the role check is plain code, not a model decision, so a member cannot use the "
          "assistant to reach a treasurer-only action, and any request to approve or move money is refused. If the AI is "
          "unavailable, the graph continues with keyword routing, a role check and one node per specialist agent. All model "
          "calls go through one gateway module:"),
    ("code", GATEWAY_CODE),
    ("p", "When the API key is missing or the API fails, every agent falls back: the Compliance Agent returns the rule engine's "
          "results, the Receipt Agent asks the member to type the values, the Planner copies last semester's lines and the "
          "AI Assistant routes by keywords. A banner tells the user the AI is offline (QA-AV-01)."),
    ("p", "For the Year-End Handoff, the code first checks for open items (pending reimbursements, approved expenses without a "
          "receipt) and blocks the handoff if there are any. It then collects the year's numbers (spending per line item, "
          "funding requests, rejected reimbursements and the Audit Agent's findings) and the Audit Agent writes the summary "
          "from only those numbers. The treasurer edits it; whether it was accepted as is or edited goes to the Decision Log. "
          "Approving it saves the audit report as PDF and CSV, and the role only moves when the incoming treasurer accepts."),
    ("h3", "Web Client Implementation"),
    ("p", "The web client is a React and TypeScript app built with Vite. It talks only to the REST API. The navigation shows "
          "only the pages a role may use, and the server enforces the same rules. The figures below are from the system tests "
          "in Section 5, taken with Playwright."),
    ("img", (SHOTS / "02_dashboard.png", 6.2)),
    ("caption", "Dashboard (treasurer)"),
    ("img", (SHOTS / "04_request_flagged.png", 6.2)),
    ("caption", "Funding request with a flag that cites UPAC Handbook Section 3.2.5"),
    ("img", (SHOTS / "03_budget_planner_draft.png", 6.2)),
    ("caption", "New budget drafted by the Planner Agent, with one line edited and one rejected"),
    ("img", (SHOTS / "06_reimbursement_form.png", 6.2)),
    ("caption", "Reimbursement form with the over-budget warning"),
    ("img", (SHOTS / "07_approvals.png", 6.2)),
    ("caption", "Approvals page with an Audit Agent flag and the adviser-limit note"),
    ("img", (SHOTS / "09_assistant.png", 6.2)),
    ("caption", "AI Assistant refusing a money action and running a compliance check"),
    ("img", (SHOTS / "13_handoff_summary.png", 6.2)),
    ("caption", "Year-End Handoff with the summary drafted by the Audit Agent"),
    ("img", (SHOTS / "12_members.png", 6.2)),
    ("caption", "Members page with the role change log"),
]

# ------------------------------------------------------------------ Section 5.1
TESTING_OVERVIEW = [
    ("p", "Testing was done at three levels. Unit tests (pytest) cover the rule engine, the citation check, the rule-and-agent "
          "merge, the fallback when the AI fails, and removing names and emails before data is sent to the model. Integration "
          "tests call the REST API with a test database and check every role rule, budgets, funding requests, reimbursements, "
          "approvals, the adviser reminder, the assistant (which tools each role gets, citation checks, refusals and that no "
          "names are sent to Claude), members and the handoff. These 37 tests pass. They run with the AI turned off and the Claude API replaced by a "
          "fake where needed, so they are repeatable and free."),
    ("p", "System tests follow the use case scenarios below and run in a real browser (Microsoft Edge) with Playwright. "
          "10 system tests cover TS-01 to TS-07; all 10 pass both with the agents on (live Claude API) "
          "and with the AI turned off. The test runs found two real defects "
          "(Problems #3 and #4), one usability defect (the reimbursement form cleared values the member had already typed "
          "when the receipt finished uploading) and one display defect (times were shown in UTC because SQLite does not store "
          "the time zone). All four were fixed."),
    ("p", "Because agent output can change between runs, the Compliance Agent also has an evaluation set of 30 funding requests "
          "with known violations, including paraphrased cases that keyword rules miss (for example a 'margarita bar') and a "
          "prompt-injection case, amounts exactly at a limit that should pass, and requests with more than one problem. The script reports how many expected violations the agent catches, false flags, and the share "
          "of flags with a valid citation."),
    ("p", "Result (12/04/2026): the agent caught 31 of the 32 expected violations (96.9%), with no false flags, and every "
          "flag cited a rule and a handbook section. This meets goal G2 (at least 90% on a 30-request test set). The first "
          "run on 11/30, with 20 requests, caught 22 of 23. Both times the miss was the 'margarita bar': the agent raised it "
          "as a question ('looks like alcohol, confirm it is non-alcoholic or remove it') instead of a flag, because no stored "
          "keyword matched, so a person still has to check items like that. It did flag 'sangria' as alcohol. Each check took "
          "between 3.9 and 7.4 seconds, under the 20-second target in QA-PE-02."),
]

# Results written into the Result column of the copied test tables (keyed by step number).
TEST_RESULTS = {
    "TS-01-01": {"date": "11/30/2026", "steps": {
        "1": "Pass. Run for Spring 2027 (Fall 2026 already has a budget; a duplicate returns an error).",
        "2": "Pass. Draft lines shown with a reason each; edits and rejections recorded.",
        "3": "Pass. Saved with the edits; total correct; 5 Decision Log entries.",
        "4": "Pass. Field rejected and Save disabled; API returns 422."}},
    "TS-02-01": {"date": "11/30/2026", "steps": {
        "1": "Pass. Draft saved.",
        "2": "Pass. Agent flagged the food item ($400 over the cap; the test data used food instead of a performer fee) citing Handbook Section 3.2.5 in 6.2 s.",
        "3": "Pass. Lowered food to $950; no open flags, Ready to Submit, PDF exported. (In one run the agent also asked whether 40 academic days remain before the event; it was dismissed with a reason.)",
        "4": "Pass. Basic rule check ran, banner shown."}},
    "TS-03-01": {"date": "11/30/2026", "steps": {
        "1": "Pass. Receipt Agent filled store, date and total ($26.98) correctly in 1.9 s; offline, the form asks for manual entry.",
        "2": "Pass. Saved as Pending; treasurer notified (in-app).",
        "3": "Partly tested: wrong file type refused (415) with a message; blurry photo not tested yet.",
        "4": "Pass. Saved and flagged over budget."}},
    "TS-04-01": {"date": "11/30/2026", "steps": {
        "1": "Pass. Approved, balance updated.",
        "2": "Pass. Waiting for Adviser.",
        "3": "Pass. Approved by adviser.",
        "4": "Pass. 403, attempt in audit log."}},
    "TS-05-01": {"date": "12/01/2026", "steps": {
        "1": "Pass. Pending reimbursement listed, handoff blocked.",
        "2": "Pass. Audit Agent summary shown for review and edited.",
        "3": "Pass. PDF and CSV saved; incoming treasurer notified in the app (no email yet).",
        "4": "Pass. Incoming is treasurer; old one is read-only (viewer)."}},
    "TS-06-01": {"date": "12/04/2026", "steps": {
        "1": "Pass. The AI Assistant ran the Compliance Agent and linked to the request; answer in 18 s.",
        "2": "Pass. Dismissed with reason, logged.",
        "3": "Pass. Fixed refusal: approvals are done by hand by the treasurer or adviser.",
        "4": "Pass. Asks one follow-up question."}},
    "TS-07-01": {"date": "12/01/2026", "steps": {
        "1": "Partly. Invite saved and shown in the app; no email (SendGrid not set up).",
        "2": "Pass with the dev sign-in (Microsoft sign-in is off, Problem #5); shows as Member.",
        "3": "Pass. Role updated and the change is logged.",
        "4": "Pass. Warning shown."}},
}

# Optional overrides for the checklist tables, e.g. {"UC-06": "OOOOO"}
CHECKLIST = {}

# ------------------------------------------------------------------ Section 6
CONCLUSION = [
    ("h1", "Conclusion"),
    ("h2", "Project Overview"),
    ("p", "The proposal (10/02), requirements (10/27) and architecture design (10/30) were completed on schedule. The coding "
          "started later than the sprint plan in the Requirements Document, so most of it was done in late November."),
    ("tcaption", "Project Timeline and Status"),
    ("table", (("Milestone", "Status"), [
        ("Proposal and presentation (10/02)", "Done. AI agents added after presentation feedback."),
        ("Requirements Document (10/27)", "Done."),
        ("Architecture Design (10/30)", "Done."),
        ("Implementation (11/30)", "All seven use cases working with four specialist agents and the AI Assistant (UC-05 and UC-07 finished 12/01; chat assistant and adviser reminder 12/04); 37 automated tests and 10 system tests pass."),
        ("Final Report (11/30)", "Submitted 11/30; this updated version 12/04."),
        ("Poster (12/04)", "Planned."),
        ("Demonstration (12/11)", "Planned: Planner draft, Compliance check with a cited flag, fix, Receipt Agent, approval and export."),
    ])),
    ("p", "The app has been developed and tested on SQLite. Running it in Docker Compose with PostgreSQL and adding "
          "pgvector search are left for later, together with Penn State Microsoft sign-in, email through SendGrid, larger agent test sets "
          "(including real receipt photos), and a usability test with two or three treasurers."),
    ("h2", "Lessons Learnt"),
    ("lib", ("Give the model a safety net. ", "The deterministic rule engine next to the Compliance Agent means a stored rule is never missed, "
             "and the agent adds value on cases the rules can't catch, such as paraphrased items. The two together are more "
             "reliable than either alone.")),
    ("lib", ("Requirements need a way to be checked. ", "'Every flag cites the handbook' only became real when code checked each "
             "citation against the stored rules. Writing requirements as things a program can verify saved time later.")),
    ("lib", ("Limit what agents can do, not just what they are told. ", "Giving agents only read and suggest tools, and keeping "
             "the role check in code, made the human-in-the-loop rule hold even if a prompt is ignored or a receipt contains "
             "injected text. It also made it safe to replace the fixed routing with a flexible chat agent (Problem #7): "
             "the agent decides what to look up, but it still cannot do anything its tools don't allow.")),
    ("lib", ("Tests find design gaps. ", "Two of the seven implementation problems were found by automated tests, not by reading "
             "the design. Writing system tests from the use case scenarios was worth it.")),
    ("lib", ("Plan the build earlier. ", "The documents were finished on time but implementation started late. Starting a small "
             "working version right after the architecture design would have left more time for testing with real users.")),
]


REFERENCES = [
    '[1] Penn State Student Affairs, "Associated Student Activities (ASA)." [Online]. Available: https://studentaffairs.psu.edu/node/519506',
    '[2] University Park Allocation Committee, "UPAC Requestor Handbook." [Online]. Available: https://upac.psu.edu/handbook',
    "[3] I. Sommerville, Software Engineering, 10th ed. Boston, MA, USA: Pearson, 2016.",
    "[4] A. van Lamsweerde, Requirements Engineering: From System Goals to UML Models to Software Specifications. Chichester, U.K.: Wiley, 2009.",
    '[5] respectIT, "A KAOS Tutorial," 2007. [Online]. Available: http://www.objectiver.com',
    "[6] A. J. Lattanze, Architecting Software Intensive Systems: A Practitioner's Guide. Boca Raton, FL, USA: Auerbach, 2008.",
    "[7] L. Bass, P. Clements and R. Kazman, Software Architecture in Practice, 3rd ed. Upper Saddle River, NJ, USA: Addison-Wesley, 2012.",
    '[8] Anthropic, "Tool use with Claude." [Online]. Available: https://docs.anthropic.com',
    '[9] LangChain, "LangGraph documentation." [Online]. Available: https://langchain-ai.github.io/langgraph',
    '[10] K. Schwaber and J. Sutherland, "The Scrum Guide," 2020. [Online]. Available: https://scrumguides.org',
    '[11] FastAPI, "FastAPI documentation." [Online]. Available: https://fastapi.tiangolo.com',
    '[12] Meta Open Source, "React documentation." [Online]. Available: https://react.dev',
    '[13] PostgreSQL Global Development Group, "Full Text Search," PostgreSQL 16 Documentation. [Online]. Available: https://www.postgresql.org/docs/16/textsearch.html',
]
