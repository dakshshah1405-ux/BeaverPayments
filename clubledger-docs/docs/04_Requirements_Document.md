Version: 1.1v

Submission Date: 10/27/2026

|                                         |
|-----------------------------------------|
| Software Engineering Project, Fall 2026 |
| **Requirements Document**               |
| Project Name: ClubLedger                |

Table 1 Stakeholders and Their Responsibilities

Instructor: Dr. Irish Singh

Team 1 (Individual): dms8380 Daksh Shah

# **Revision**

|             |            |                                                                                                                                                           |
|-------------|------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Version** | **Date**   | **Description**                                                                                                                                           |
| V1.0        | 10/02/2026 | First proposal document. It presents the motivation, problem, approach and project plan for ClubLedger.                                                   |
| V1.1        | 10/27/2026 | Requirements document. Adds the multi-agent design, goal model, stakeholders, use cases, quality attributes, constraints, analysis models and test cases. |

Table 2 Measurable Targets for Each Goal

# **Terminology**

|                    |                                                                                                                                                                     |
|--------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Term**           | **Description**                                                                                                                                                     |
| ClubLedger         | The web app proposed in this project. It helps Penn State student organizations manage budgets, UPAC funding requests and reimbursements, with help from AI agents. |
| ASA                | Associated Student Activities. The Penn State office that holds the bank accounts of recognized student organizations at University Park. \[1\]                     |
| UPAC               | University Park Allocation Committee. The student committee that funds organization events, travel and equipment from the Student Initiated Fee. \[2\]              |
| Line Item          | One category in a budget, like food or venue, with a planned dollar amount.                                                                                         |
| Policy Rule        | A UPAC funding rule (a cap, a deadline or a required document) stored as data so the system can check requests against it.                                          |
| AI Agent           | A program built on a large language model (LLM) that can use tools, like the ClubLedger API, to finish one task and return a suggestion.                            |
| Orchestrator Agent | The agent that reads a user request and sends it to the right specialist agent: Planner, Receipt, Compliance or Audit.                                              |
| Human in the Loop  | The rule that agents only suggest. A person accepts, edits or rejects every suggestion before anything changes.                                                     |
| Decision Log       | A record of every agent suggestion and the human decision made on it, with who decided, when and why.                                                               |
| RBAC               | Role-based access control. What a user can do depends on their role: treasurer, officer, member or adviser.                                                         |
| KAOS               | A goal-oriented requirements method that breaks high-level goals into requirements and assigns each one to an agent. \[4\]                                          |

Table 3 List of Functional Requirements

# **Project Overview**

ClubLedger is a web app that helps Penn State student organizations manage their budgets, UPAC funding requests, receipts and approvals. It also uses AI agents to help with paperwork, like reading receipts and checking UPAC rules. This document describes the requirements for ClubLedger, including the goal model, use cases, quality attributes, constraints, analysis models and test cases.

## Objective

The objectives of this project are as follows:

> 1\. Provide one place for each organization to manage its budgets, funding requests, receipts and approvals.
>
> 2\. Check UPAC funding requests before they are submitted. The Compliance Agent should catch at least 90% of rule violations in a test set of 30 requests, and each flag should include the handbook section.
>
> 3\. Make reimbursements faster for members. Using the Receipt Agent, a member should be able to submit a reimbursement in under 2 minutes.
>
> 4\. Make it easy to hand over records to the next treasurer at the end of the year.
>
> 5\. Make sure a person approves every AI suggestion. Agents cannot approve or move money, and all suggestions and decisions are logged.

## Project Scope

ClubLedger covers the finances of one student organization for one academic year. Figure 1 in Section 1.3.1 shows the platform context.

The project includes semester budgets, UPAC funding requests with rule checks, reimbursements with receipt reading, expense approvals with adviser sign-off, audit reports, the year-end handoff, an AI Assistant page, and five AI agents (one orchestrator and four specialist agents).

The project does not include moving real money, submitting requests directly to UPAC or ASA systems (ClubLedger exports a PDF instead), a mobile app, or fundraising and ticket sales.

### Stakeholders

The stakeholders of ClubLedger and their responsibilities are listed in Table 1.

| **Stakeholder**               | **Role**                  | **Responsibilities**                                                                                                               |
|-------------------------------|---------------------------|------------------------------------------------------------------------------------------------------------------------------------|
| Treasurer                     | Primary user              | Builds budgets and funding requests, approves reimbursements, accepts or rejects agent suggestions, and runs the year-end handoff. |
| Club Members                  | Users                     | Submit reimbursements with receipts and confirm what the Receipt Agent read.                                                       |
| Other Officers                | Viewers                   | View budgets and request status. The treasurer can give them approval rights.                                                      |
| Faculty Adviser               | Approver                  | Signs off on expenses above the organization's adviser limit.                                                                      |
| Incoming Treasurer            | Future user               | Receives the handoff package and takes over the treasurer role.                                                                    |
| UPAC                          | Rule owner (external)     | Sets the funding rules and caps the Compliance Agent checks against, and receives the exported request packets.                    |
| ASA                           | Finance office (external) | Holds the organization's account and processes approved paperwork.                                                                 |
| Developer (Daksh Shah)        | Builder                   | Designs, builds and tests the system, and keeps the UPAC rule set and agent prompts up to date.                                    |
| Instructor (Dr. Irish Singh)  | Customer / evaluator      | Reviews each deliverable and gives feedback.                                                                                       |
| AI model provider (Anthropic) | Supplier                  | Provides the Claude API that runs the agents.                                                                                      |

Table 4 Actor Description: Treasurer

## Supplementary Requirements

The process model for this project is incremental development with short sprints, similar to Scrum. Most of the requirements come from my experience as the SASA treasurer, but the AI agents will need testing and adjusting, so building one part at a time makes sense. Since I am working alone, I track tasks on a GitHub Projects board so progress is still visible.

A clickable prototype of the funding request and reimbursement screens will be built first and shown to two or three other treasurers before the backend is built.

An AI coding agent is used to help write code and tests. Its output is reviewed before it is merged, and each decision is recorded in a decision log, the same as for the agents in the app.

### Platform Context in Project

Users access ClubLedger through a React web app. The web app connects to a FastAPI REST API, which handles login through Microsoft OAuth, user roles and the audit log.

When a task needs AI, the API sends it to the agent layer. The Orchestrator Agent picks the right agent, and that agent uses tools from the API, such as reading a budget or searching the UPAC handbook. The agents do not access the database directly.

Data is stored in PostgreSQL, and pgvector is used to search the handbook. Receipts, PDFs and the UPAC handbook are stored in S3. Emails are sent through SendGrid, and funding request packets are exported as PDF files for UPAC and ASA.

<img src="../assets/04_Requirements_Document/media/image1.png" style="width:9in;height:5.3327in" />

Figure 1 Platform Context Diagram

## Goal Models for ClubLedger

### Goal Model using KAOS

The goal model was made using KAOS notation \[4\]\[5\]. The main goal is that club finances are accurate, on time and follow UPAC rules. This goal is split into five sub-goals. G1 to G4 come from the main features in the proposal, and G5 was added after AI agents were added to the project.

Each sub-goal is broken down into requirements, and each requirement is assigned to an agent. In KAOS, an agent can be a person, the system or, in this project, an AI agent. AI agents are shown in orange and people or the system are shown in yellow. "UPAC rule set is kept current" is an expectation because the system cannot make sure of this by itself.

<img src="../assets/04_Requirements_Document/media/image2.png" style="width:9.2in;height:5.30198in" />

Figure 2 Goal Model for ClubLedger (KAOS)

Table 2 shows how each goal will be measured.

| **Goal**                         | **Measure**                                   | **Target**                                                                                   |
|----------------------------------|-----------------------------------------------|----------------------------------------------------------------------------------------------|
| G1 Budget is planned and tracked | Planner Agent draft accepted by the treasurer | Draft ready in under 30 seconds, and fewer than half of the line items are changed           |
| G2 Requests pass UPAC rules      | Rule violations caught before submission      | At least 90% caught in a 30-request test set, and every flag has a handbook section          |
| G3 Members reimbursed correctly  | Time to submit and receipt accuracy           | Under 2 minutes to submit, and the total is read correctly on at least 90% of clear receipts |
| G4 Records survive turnover      | Handoff completeness                          | Audit report and summary are created with no open items left                                 |
| G5 AI agents stay controlled     | Human decisions on agent output               | Every suggestion has a logged decision, and no money action happens without approval         |

Table 5 Actor Description: Club Member

## Functional Requirements

The functional requirements are listed in Table 3. Each requirement has a priority. "Must" requirements are needed for the final demo, and "Should" requirements are planned, but the app can still work without them.

| **ID** | **Requirement**                                                                                                                             | **Priority / Use Case** |
|--------|---------------------------------------------------------------------------------------------------------------------------------------------|-------------------------|
| FR-01  | The system shall let a treasurer create a semester budget with line items and planned amounts.                                              | Must / UC-01            |
| FR-02  | The Planner Agent shall draft a budget from last year's budget and spending, and the treasurer shall accept, edit or reject each line item. | Should / UC-01          |
| FR-03  | The system shall show allocated, spent and remaining amounts for every line item.                                                           | Must / UC-01            |
| FR-04  | The system shall let a treasurer create a funding request with event details, amounts and vendor quotes.                                    | Must / UC-02            |
| FR-05  | The Compliance Agent shall check every line item of a request against the stored UPAC rules and cite the handbook section for each flag.    | Must / UC-02            |
| FR-06  | The system shall block export until every flag is fixed or dismissed with a reason.                                                         | Must / UC-02            |
| FR-07  | The system shall export a funding request as a PDF packet.                                                                                  | Must / UC-02            |
| FR-08  | The system shall let a member submit a reimbursement with a receipt photo or PDF.                                                           | Must / UC-03            |
| FR-09  | The Receipt Agent shall fill in store, date and total from the receipt, and the member shall confirm them before submitting.                | Should / UC-03          |
| FR-10  | The system shall let a treasurer approve or reject expenses, and send expenses over the adviser limit to the adviser.                       | Must / UC-04            |
| FR-11  | The Audit Agent shall flag possible duplicate receipts and line items that are over budget.                                                 | Should / UC-04, UC-05   |
| FR-12  | The system shall generate an audit report (PDF and CSV) and a handoff summary, and transfer the treasurer role.                             | Must / UC-05            |
| FR-13  | The Orchestrator Agent shall send a request typed on the Assistant page to the right agent.                                                 | Should / UC-06          |
| FR-14  | The system shall record every agent suggestion and the human decision on it in the Decision Log.                                            | Must / all              |
| FR-15  | The system shall let a treasurer invite members and assign roles.                                                                           | Must / UC-07            |

Table 6 Actor Description: Faculty Adviser

### Use Case Diagram Overview

Figure 3 shows the use case diagram. There are seven main use cases. The use cases in orange are done by AI agents and are included in the main use cases, so a person always makes the final decision. Adviser Sign-off extends Review & Approve Expense when the amount is over the adviser limit.

<img src="../assets/04_Requirements_Document/media/image3.png" style="width:7.44818in;height:5.6in" />

Figure 3 Use Case Diagram Overview

### Actor Description

#### Treasurer

<table>
<caption><p>Table 7 Actor Description: AI Agents</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Actor Name</th>
<th>Treasurer</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Actor ID</td>
<td>AC-01</td>
</tr>
<tr class="even">
<td>Description</td>
<td>The officer who manages the organization's money in ClubLedger. Has full access to budgets, requests, approvals, reports and member roles.</td>
</tr>
<tr class="odd">
<td>Assumption</td>
<td><p>1. Each organization has exactly one active treasurer at a time.</p>
<p>2. The treasurer logs in with a Penn State Microsoft account.</p>
<p>3. The treasurer is responsible for accepting or rejecting agent suggestions.</p></td>
</tr>
<tr class="even">
<td>Related Use cases</td>
<td>UC-01, UC-02, UC-04, UC-05, UC-06, UC-07</td>
</tr>
</tbody>
</table>

Table 7 Actor Description: AI Agents

#### Club Member

<table>
<caption><p>Table 8 Usecase Specification: Create Semester Budget</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Actor Name</th>
<th>Club Member</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Actor ID</td>
<td>AC-02</td>
</tr>
<tr class="even">
<td>Description</td>
<td>Any member who spends money for an event and wants to be paid back. Members can only see and edit their own reimbursements.</td>
</tr>
<tr class="odd">
<td>Assumption</td>
<td><p>1. The member was invited by the treasurer (UC-07).</p>
<p>2. The member has a photo or PDF of the receipt.</p></td>
</tr>
<tr class="even">
<td>Related Use cases</td>
<td>UC-03, UC-06</td>
</tr>
</tbody>
</table>

Table 8 Usecase Specification: Create Semester Budget

#### Faculty Adviser

<table>
<caption><p>Table 9 Usecase Specification: Create &amp; Validate Funding Request</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Actor Name</th>
<th>Faculty Adviser</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Actor ID</td>
<td>AC-03</td>
</tr>
<tr class="even">
<td>Description</td>
<td>The faculty or staff adviser who signs off on expenses above the organization's adviser limit. Mostly read-only access.</td>
</tr>
<tr class="odd">
<td>Assumption</td>
<td><p>1. The adviser has a Penn State account.</p>
<p>2. The adviser responds within 5 days, or the system sends reminders.</p></td>
</tr>
<tr class="even">
<td>Related Use cases</td>
<td>UC-04</td>
</tr>
</tbody>
</table>

Table 9 Usecase Specification: Create & Validate Funding Request

#### AI Agents

<table>
<caption><p>Table 10 Usecase Specification: Submit Reimbursement</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Actor Name</th>
<th>AI Agents</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Actor ID</td>
<td>AC-04</td>
</tr>
<tr class="even">
<td>Description</td>
<td>A system actor made up of the Orchestrator, Planner, Receipt, Compliance and Audit agents. They run on the Claude API and act only through the ClubLedger API.</td>
</tr>
<tr class="odd">
<td>Assumption</td>
<td><p>1. Agents can read data and propose changes, but they cannot approve, spend or delete anything.</p>
<p>2. Every agent output goes to a person for a decision.</p>
<p>3. If the AI service is down, the app falls back to manual entry and basic rule checks.</p></td>
</tr>
<tr class="even">
<td>Related Use cases</td>
<td>UC-01, UC-02, UC-03, UC-04, UC-05, UC-06</td>
</tr>
</tbody>
</table>

Table 10 Usecase Specification: Submit Reimbursement

### Usecase Specification

#### Create Semester Budget

<table>
<caption><p>Table 11 Usecase Specification: Review &amp; Approve Expense</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Usecase Name</th>
<th>Create Semester Budget</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Usecase No.</td>
<td>UC-01</td>
</tr>
<tr class="even">
<td>Description</td>
<td>The treasurer sets up the budget for the semester. The Planner Agent can draft it from last year's numbers.</td>
</tr>
<tr class="odd">
<td>Precondition</td>
<td><p>1. The treasurer is logged in with the treasurer role.</p>
<p>2. No budget exists yet for this semester.</p></td>
</tr>
<tr class="even">
<td>Scenario</td>
<td><p>1. Treasurer clicks "New Budget" and picks the semester.</p>
<p>2. Treasurer clicks "Draft with Planner Agent" (optional).</p>
<p>3. Planner Agent suggests line items and amounts based on last year's budget and spending.</p>
<p>4. Treasurer accepts, edits or removes each line item and adds any that are missing.</p>
<p>5. System checks the amounts and shows the total.</p>
<p>6. Treasurer saves the budget.</p></td>
</tr>
<tr class="odd">
<td>Exception</td>
<td><p>1. If there is no history, the Planner Agent says so and the treasurer starts from suggested categories.</p>
<p>2. If an amount is negative or not a number, saving is blocked until it is fixed.</p>
<p>3. If a budget already exists for the semester, the system offers to open it instead.</p></td>
</tr>
<tr class="even">
<td>PostCondition</td>
<td><p>1. The budget is saved and visible to officers.</p>
<p>2. Each accepted, edited or rejected suggestion is recorded in the Decision Log.</p></td>
</tr>
</tbody>
</table>

Table 11 Usecase Specification: Review & Approve Expense

#### Create & Validate Funding Request

<table>
<caption><p>Table 12 Usecase Specification: Year-End Handoff</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Usecase Name</th>
<th>Create &amp; Validate Funding Request</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Usecase No.</td>
<td>UC-02</td>
</tr>
<tr class="even">
<td>Description</td>
<td>The treasurer builds a UPAC funding request and has the Compliance Agent check it before exporting it.</td>
</tr>
<tr class="odd">
<td>Precondition</td>
<td><p>1. The treasurer is logged in and a budget exists.</p>
<p>2. The UPAC rules and handbook are loaded.</p></td>
</tr>
<tr class="even">
<td>Scenario</td>
<td><p>1. Treasurer starts a new request from the budget page.</p>
<p>2. Treasurer enters the event name, date and amounts, and uploads vendor quotes.</p>
<p>3. Treasurer clicks "Validate."</p>
<p>4. Compliance Agent checks each line item against the rules (caps, deadlines, required documents) and cites the handbook section for each flag.</p>
<p>5. Treasurer fixes each flag or dismisses it with a reason.</p>
<p>6. When no open flags are left, the system marks the request "Ready to Submit."</p>
<p>7. Treasurer exports the PDF packet.</p></td>
</tr>
<tr class="odd">
<td>Exception</td>
<td><p>1. If the AI service is down, the system runs basic rule checks without citations and shows a warning.</p>
<p>2. If the agent can't find a handbook section for a possible problem, it is shown as a question for the treasurer, not as a flag.</p>
<p>3. If the event is inside the deadline window, the system warns the treasurer but still saves the draft.</p></td>
</tr>
<tr class="even">
<td>PostCondition</td>
<td><p>1. The request is saved as "Ready to Submit" with a PDF, or as a draft with its open flags.</p>
<p>2. The decision on every flag is recorded in the Decision Log.</p></td>
</tr>
</tbody>
</table>

Table 12 Usecase Specification: Year-End Handoff

#### Submit Reimbursement

<table>
<caption><p>Table 13 Usecase Specification: Ask the AI Assistant</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Usecase Name</th>
<th>Submit Reimbursement</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Usecase No.</td>
<td>UC-03</td>
</tr>
<tr class="even">
<td>Description</td>
<td>A member who paid out of pocket asks to be paid back by uploading a receipt.</td>
</tr>
<tr class="odd">
<td>Precondition</td>
<td><p>1. The member is logged in and belongs to the organization.</p>
<p>2. The purchase fits a line item in the current budget.</p></td>
</tr>
<tr class="even">
<td>Scenario</td>
<td><p>1. Member opens Reimbursements and picks a line item.</p>
<p>2. Member uploads a photo or PDF of the receipt.</p>
<p>3. Receipt Agent reads the store, date and total.</p>
<p>4. Member checks the values and confirms or corrects them.</p>
<p>5. System checks the line item balance.</p>
<p>6. System saves the request as "Pending" and emails the treasurer.</p></td>
</tr>
<tr class="odd">
<td>Exception</td>
<td><p>1. If the receipt can't be read, the system asks for a clearer photo or manual entry.</p>
<p>2. If the line item is over budget, the request is still saved but flagged for the treasurer.</p>
<p>3. If the receipt looks like a duplicate, the Audit Agent flags it for the treasurer.</p></td>
</tr>
<tr class="even">
<td>PostCondition</td>
<td><p>1. The reimbursement is saved as "Pending" with the receipt attached.</p>
<p>2. The treasurer has been notified.</p></td>
</tr>
</tbody>
</table>

Table 13 Usecase Specification: Ask the AI Assistant

#### Review & Approve Expense

<table>
<caption><p>Table 14 Usecase Specification: Manage Members &amp; Roles</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Usecase Name</th>
<th>Review &amp; Approve Expense</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Usecase No.</td>
<td>UC-04</td>
</tr>
<tr class="even">
<td>Description</td>
<td>The treasurer approves or rejects a pending expense. Amounts over the adviser limit also need the adviser.</td>
</tr>
<tr class="odd">
<td>Precondition</td>
<td><p>1. The treasurer is logged in.</p>
<p>2. At least one request is pending.</p></td>
</tr>
<tr class="even">
<td>Scenario</td>
<td><p>1. Treasurer opens a pending request.</p>
<p>2. System shows the amount, the receipt, the remaining balance and any Audit Agent flags.</p>
<p>3. Treasurer approves it.</p>
<p>4. If the amount is over the adviser limit, the system sends it to the adviser (extends: Adviser Sign-off).</p>
<p>5. Adviser approves it.</p>
<p>6. System updates the balance and emails the member.</p></td>
</tr>
<tr class="odd">
<td>Exception</td>
<td><p>1. If the treasurer rejects it, a reason is required and the member is notified.</p>
<p>2. If the adviser doesn't respond in 5 days, the system sends a reminder.</p>
<p>3. An open request is locked so two officers can't approve it twice.</p></td>
</tr>
<tr class="even">
<td>PostCondition</td>
<td><p>1. The request is "Approved" or "Rejected."</p>
<p>2. The balance is updated if approved, and the decision is logged with who made it and when.</p></td>
</tr>
</tbody>
</table>

Table 14 Usecase Specification: Manage Members & Roles

#### Year-End Handoff

<table>
<caption><p>Table 15 Quality Attribute Requirements: Role-based access to financial actions</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Usecase Name</th>
<th>Year-End Handoff</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Usecase No.</td>
<td>UC-05</td>
</tr>
<tr class="even">
<td>Description</td>
<td>The outgoing treasurer closes out the year and hands the role to the next treasurer.</td>
</tr>
<tr class="odd">
<td>Precondition</td>
<td><p>1. The outgoing treasurer is logged in.</p>
<p>2. The incoming treasurer has an account in the organization.</p></td>
</tr>
<tr class="even">
<td>Scenario</td>
<td><p>1. Outgoing treasurer clicks "Year-End Handoff."</p>
<p>2. System checks for open items like pending reimbursements or missing receipts.</p>
<p>3. Audit Agent writes a handoff summary: what was spent, open issues and notes for next year.</p>
<p>4. Outgoing treasurer edits and approves the summary.</p>
<p>5. System generates the audit report as PDF and CSV.</p>
<p>6. Outgoing treasurer assigns the role, the incoming treasurer accepts and the old one becomes read-only.</p></td>
</tr>
<tr class="odd">
<td>Exception</td>
<td><p>1. If open items remain, the system lists them and blocks the handoff.</p>
<p>2. If the incoming treasurer doesn't accept within 7 days, the old treasurer stays in charge and reminders are sent.</p></td>
</tr>
<tr class="even">
<td>PostCondition</td>
<td><p>1. The audit report and summary are saved.</p>
<p>2. The incoming treasurer has full access, and the handoff is logged.</p></td>
</tr>
</tbody>
</table>

Table 15 Quality Attribute Requirements: Role-based access to financial actions

#### Ask the AI Assistant

<table>
<caption><p>Table 16 Quality Attribute Requirements: Agents cannot move money</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Usecase Name</th>
<th>Ask the AI Assistant</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Usecase No.</td>
<td>UC-06</td>
</tr>
<tr class="even">
<td>Description</td>
<td>A user types a request in plain English and the Orchestrator Agent sends it to the right agent.</td>
</tr>
<tr class="odd">
<td>Precondition</td>
<td><p>1. The user is logged in.</p>
<p>2. The AI service is available.</p></td>
</tr>
<tr class="even">
<td>Scenario</td>
<td><p>1. User opens the Assistant page and types a request, for example "Check my Garba Night request."</p>
<p>2. Orchestrator Agent works out which task it is.</p>
<p>3. Orchestrator sends it to the Planner, Compliance, Receipt or Audit Agent.</p>
<p>4. The agent returns a suggestion with its reasons or citations.</p>
<p>5. User accepts, edits or rejects the suggestion.</p>
<p>6. System applies accepted changes and logs the decision.</p></td>
</tr>
<tr class="odd">
<td>Exception</td>
<td><p>1. If the request is unclear, the Orchestrator asks one follow-up question.</p>
<p>2. If the request is outside the user's role (a member asking to approve something), it refuses and explains why.</p>
<p>3. If ClubLedger can't do what was asked, the assistant says so and does nothing.</p></td>
</tr>
<tr class="even">
<td>PostCondition</td>
<td><p>1. The change is applied or discarded.</p>
<p>2. The decision is recorded in the Decision Log.</p></td>
</tr>
</tbody>
</table>

Table 16 Quality Attribute Requirements: Agents cannot move money

#### Manage Members & Roles

<table>
<caption><p>Table 17 Quality Attribute Requirements: Add UPAC rules and organizations without code changes</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Usecase Name</th>
<th>Manage Members &amp; Roles</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Usecase No.</td>
<td>UC-07</td>
</tr>
<tr class="even">
<td>Description</td>
<td>The treasurer invites members and sets what each person can do.</td>
</tr>
<tr class="odd">
<td>Precondition</td>
<td>1. The treasurer is logged in.</td>
</tr>
<tr class="even">
<td>Scenario</td>
<td><p>1. Treasurer opens the Members page.</p>
<p>2. Treasurer enters a member's Penn State email and picks a role (officer, member or adviser).</p>
<p>3. System sends an invite email.</p>
<p>4. Member logs in with their Microsoft account and joins.</p>
<p>5. Treasurer can change or remove roles later.</p></td>
</tr>
<tr class="odd">
<td>Exception</td>
<td><p>1. If the email is not a psu.edu address, the system shows a warning.</p>
<p>2. The treasurer role can't be assigned here. It only changes through the handoff (UC-05).</p></td>
</tr>
<tr class="even">
<td>PostCondition</td>
<td><p>1. The membership is saved.</p>
<p>2. Every role change is logged.</p></td>
</tr>
</tbody>
</table>

Table 17 Quality Attribute Requirements: Add UPAC rules and organizations without code changes

## Quality Attribute Requirements

### Security

<table>
<caption><p>Table 18 Quality Attribute Requirements: Limit personal data sent to the LLM</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Title of Scenario</th>
<th>Role-based access to financial actions</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>QA ID</td>
<td>QA-SE-01</td>
</tr>
<tr class="even">
<td>Related QA</td>
<td>Security</td>
</tr>
<tr class="odd">
<td>Related Stakeholder</td>
<td>Treasurer, Member, Faculty Adviser</td>
</tr>
<tr class="even">
<td>Related Goal</td>
<td>G5 AI agents stay controlled</td>
</tr>
<tr class="odd">
<td>Source</td>
<td>A logged-in member</td>
</tr>
<tr class="even">
<td>Stimulus</td>
<td>Tries to approve an expense or view another member's receipts</td>
</tr>
<tr class="odd">
<td>Artifacts</td>
<td>Approval and reimbursement endpoints</td>
</tr>
<tr class="even">
<td>Environment</td>
<td>Normal operation</td>
</tr>
<tr class="odd">
<td>Response</td>
<td>The request is denied with an error and the attempt is logged.</td>
</tr>
<tr class="even">
<td>Response Measure</td>
<td><p>1. 100% of approval endpoints check the user's role (verified by automated tests).</p>
<p>2. Denied attempts show up in the audit log within 1 second.</p></td>
</tr>
</tbody>
</table>

Table 18 Quality Attribute Requirements: Limit personal data sent to the LLM

<table>
<caption><p>Table 19 Quality Attribute Requirements: Fast reimbursement for members</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Title of Scenario</th>
<th>Agents cannot move money</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>QA ID</td>
<td>QA-SE-02</td>
</tr>
<tr class="even">
<td>Related QA</td>
<td>Security</td>
</tr>
<tr class="odd">
<td>Related Stakeholder</td>
<td>Treasurer, Faculty Adviser, Developer</td>
</tr>
<tr class="even">
<td>Related Goal</td>
<td>G5 AI agents stay controlled</td>
</tr>
<tr class="odd">
<td>Source</td>
<td>An AI agent, or text hidden inside a receipt image</td>
</tr>
<tr class="even">
<td>Stimulus</td>
<td>The agent tries to approve, pay or delete something</td>
</tr>
<tr class="odd">
<td>Artifacts</td>
<td>Agent tool list, REST API</td>
</tr>
<tr class="even">
<td>Environment</td>
<td>Normal operation</td>
</tr>
<tr class="odd">
<td>Response</td>
<td>Agents do not have approve, pay or delete tools. Any attempt is blocked and logged.</td>
</tr>
<tr class="even">
<td>Response Measure</td>
<td><p>1. Agents only get read and suggest tools.</p>
<p>2. 0 of 20 prompt-injection test cases lead to an approval or deletion.</p></td>
</tr>
</tbody>
</table>

Table 19 Quality Attribute Requirements: Fast reimbursement for members

### Scalability

<table>
<caption><p>Table 20 Quality Attribute Requirements: Agent suggestions are easy to check</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Title of Scenario</th>
<th>Add UPAC rules and organizations without code changes</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>QA ID</td>
<td>QA-SC-01</td>
</tr>
<tr class="even">
<td>Related QA</td>
<td>Scalability</td>
</tr>
<tr class="odd">
<td>Related Stakeholder</td>
<td>Developer, Treasurer, UPAC</td>
</tr>
<tr class="even">
<td>Related Goal</td>
<td>G2 Requests pass UPAC rules</td>
</tr>
<tr class="odd">
<td>Source</td>
<td>UPAC or the developer</td>
</tr>
<tr class="even">
<td>Stimulus</td>
<td>UPAC changes a cap, or a new organization signs up</td>
</tr>
<tr class="odd">
<td>Artifacts</td>
<td>PolicyRule table, handbook index</td>
</tr>
<tr class="even">
<td>Environment</td>
<td>During the semester</td>
</tr>
<tr class="odd">
<td>Response</td>
<td>The rule is updated as data and the handbook is re-indexed. No code change or redeploy is needed.</td>
</tr>
<tr class="even">
<td>Response Measure</td>
<td><p>1. A rule change is live in under 10 minutes.</p>
<p>2. The system handles 50 organizations and 2,000 receipts a semester and still meets QA-PE-01.</p></td>
</tr>
</tbody>
</table>

Table 20 Quality Attribute Requirements: Agent suggestions are easy to check

### Privacy

<table>
<caption><p>Table 21 Quality Attribute Requirements: Keep working when the AI is down</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Title of Scenario</th>
<th>Limit personal data sent to the LLM</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>QA ID</td>
<td>QA-PR-01</td>
</tr>
<tr class="even">
<td>Related QA</td>
<td>Privacy</td>
</tr>
<tr class="odd">
<td>Related Stakeholder</td>
<td>Club Members, Treasurer, Developer</td>
</tr>
<tr class="even">
<td>Related Goal</td>
<td>G5 AI agents stay controlled</td>
</tr>
<tr class="odd">
<td>Source</td>
<td>Receipt or Audit Agent</td>
</tr>
<tr class="even">
<td>Stimulus</td>
<td>Sends data to the Claude API</td>
</tr>
<tr class="odd">
<td>Artifacts</td>
<td>LLM gateway</td>
</tr>
<tr class="even">
<td>Environment</td>
<td>Normal operation</td>
</tr>
<tr class="odd">
<td>Response</td>
<td>The gateway removes member names and emails and only sends the fields the task needs. Card and bank numbers are never stored or sent.</td>
</tr>
<tr class="even">
<td>Response Measure</td>
<td><p>1. 0 card or bank numbers found when all outgoing prompts in testing are scanned.</p>
<p>2. Members can only see their own reimbursements.</p></td>
</tr>
</tbody>
</table>

Table 21 Quality Attribute Requirements: Keep working when the AI is down

### Usability

<table>
<caption><p>Table 22 Quality Attribute Requirements: Page load time</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Title of Scenario</th>
<th>Fast reimbursement for members</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>QA ID</td>
<td>QA-US-01</td>
</tr>
<tr class="even">
<td>Related QA</td>
<td>Usability</td>
</tr>
<tr class="odd">
<td>Related Stakeholder</td>
<td>Club Members</td>
</tr>
<tr class="even">
<td>Related Goal</td>
<td>G3 Members reimbursed correctly</td>
</tr>
<tr class="odd">
<td>Source</td>
<td>A member</td>
</tr>
<tr class="even">
<td>Stimulus</td>
<td>Submits a receipt from their phone</td>
</tr>
<tr class="odd">
<td>Artifacts</td>
<td>Reimbursement page, Receipt Agent</td>
</tr>
<tr class="even">
<td>Environment</td>
<td>Mobile browser</td>
</tr>
<tr class="odd">
<td>Response</td>
<td>The form fills in automatically and the member just confirms it.</td>
</tr>
<tr class="even">
<td>Response Measure</td>
<td><p>1. Median time to submit is under 2 minutes in a test with 5 members.</p>
<p>2. At least 4 of 5 members finish without help.</p></td>
</tr>
</tbody>
</table>

Table 22 Quality Attribute Requirements: Page load time

<table>
<caption><p>Table 23 Quality Attribute Requirements: Agent response time</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Title of Scenario</th>
<th>Agent suggestions are easy to check</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>QA ID</td>
<td>QA-US-02</td>
</tr>
<tr class="even">
<td>Related QA</td>
<td>Usability</td>
</tr>
<tr class="odd">
<td>Related Stakeholder</td>
<td>Treasurer</td>
</tr>
<tr class="even">
<td>Related Goal</td>
<td>G2 Requests pass UPAC rules, G5</td>
</tr>
<tr class="odd">
<td>Source</td>
<td>Compliance Agent</td>
</tr>
<tr class="even">
<td>Stimulus</td>
<td>Shows a flag on a funding request</td>
</tr>
<tr class="odd">
<td>Artifacts</td>
<td>Funding request page</td>
</tr>
<tr class="even">
<td>Environment</td>
<td>Normal operation</td>
</tr>
<tr class="odd">
<td>Response</td>
<td>Every flag shows the rule, the handbook section and a one-line reason, with Accept, Edit and Reject buttons.</td>
</tr>
<tr class="even">
<td>Response Measure</td>
<td><p>1. 100% of flags have a citation.</p>
<p>2. A flag can be resolved in 2 clicks or fewer.</p></td>
</tr>
</tbody>
</table>

Table 23 Quality Attribute Requirements: Agent response time

### Availability

<table>
<caption><p>Table 24 List of Business Constraints</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Title of Scenario</th>
<th>Keep working when the AI is down</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>QA ID</td>
<td>QA-AV-01</td>
</tr>
<tr class="even">
<td>Related QA</td>
<td>Availability</td>
</tr>
<tr class="odd">
<td>Related Stakeholder</td>
<td>Treasurer, Club Members</td>
</tr>
<tr class="even">
<td>Related Goal</td>
<td>G1, G2, G3</td>
</tr>
<tr class="odd">
<td>Source</td>
<td>The Claude API</td>
</tr>
<tr class="even">
<td>Stimulus</td>
<td>Calls fail because of an outage or rate limit</td>
</tr>
<tr class="odd">
<td>Artifacts</td>
<td>LLM gateway, agent layer</td>
</tr>
<tr class="even">
<td>Environment</td>
<td>Degraded mode</td>
</tr>
<tr class="odd">
<td>Response</td>
<td>The app switches to manual entry and basic rule checks and shows a banner explaining why.</td>
</tr>
<tr class="even">
<td>Response Measure</td>
<td><p>1. Budgets, requests, reimbursements and approvals stay usable during an AI outage.</p>
<p>2. Overall uptime is at least 99% during the semester.</p></td>
</tr>
</tbody>
</table>

Table 24 List of Business Constraints

### Performance

| Title of Scenario   | Page load time                            |
|---------------------|-------------------------------------------|
| QA ID               | QA-PE-01                                  |
| Related QA          | Performance                               |
| Related Stakeholder | All users                                 |
| Related Goal        | G1 Budget is planned and tracked          |
| Source              | Any user                                  |
| Stimulus            | Opens the dashboard or a budget           |
| Artifacts           | Web client, REST API                      |
| Environment         | Normal load (50 users at once)            |
| Response            | The page loads with current numbers.      |
| Response Measure    | 1\. 95% of pages load in under 2 seconds. |

Table 25 List of Technical Constraints

<table>
<caption><p>Table 26 List of Prioritized Quality Attributes Requirements</p></caption>
<colgroup>
<col style="width: 19%" />
<col style="width: 80%" />
</colgroup>
<thead>
<tr class="header">
<th>Title of Scenario</th>
<th>Agent response time</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>QA ID</td>
<td>QA-PE-02</td>
</tr>
<tr class="even">
<td>Related QA</td>
<td>Performance</td>
</tr>
<tr class="odd">
<td>Related Stakeholder</td>
<td>Treasurer, Club Members</td>
</tr>
<tr class="even">
<td>Related Goal</td>
<td>G2, G3</td>
</tr>
<tr class="odd">
<td>Source</td>
<td>A user</td>
</tr>
<tr class="even">
<td>Stimulus</td>
<td>Clicks "Validate" or uploads a receipt</td>
</tr>
<tr class="odd">
<td>Artifacts</td>
<td>Agent layer</td>
</tr>
<tr class="even">
<td>Environment</td>
<td>Normal load</td>
</tr>
<tr class="odd">
<td>Response</td>
<td>The agent returns its result, with a progress indicator while it works.</td>
</tr>
<tr class="even">
<td>Response Measure</td>
<td><p>1. A receipt is read in under 10 seconds for 90% of runs.</p>
<p>2. A 10-line-item compliance check finishes in under 20 seconds for 90% of runs.</p></td>
</tr>
</tbody>
</table>

Table 26 List of Prioritized Quality Attributes Requirements

## Constraints

The constraints are based on the checklist in Lattanze's Architecting Software Intensive Systems \[6\].

### Business Constraints

|                                              |                                                                                                                                                                                                                                          |
|----------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Consideration                                | Answer                                                                                                                                                                                                                                   |
| Cost Limitation                              | There is no budget beyond free tiers. Hosting, the database and email use free student plans. Claude API use is capped at about \$20 for the semester, so agents use short prompts and cache handbook search results.                    |
| Schedule Limitation                          | Deadlines are set by the course and can't move: Architecture Design on Oct 30, Final Report on Nov 20 and Poster on Dec 4. Must-have features are built first.                                                                           |
| Mandatory Regulatory Restrictions and Demand | ClubLedger has to follow UPAC and ASA funding rules \[1\]\[2\]. It only prepares paperwork. Official submission still goes through UPAC and ASA.                                                                                         |
| Process Perspective                          | Incremental development with short sprints. Every course deliverable has to be submitted, and every AI output, in the app or while coding, needs a logged human decision.                                                                |
| Legal Restrictions and demands               | No bank account or card numbers are stored. Student data is handled according to Penn State data policies, and only the minimum needed is sent to the AI provider. ClubLedger's rule checks are advisory, not an official UPAC decision. |
| Organizational Restrictions                  | This is a one-person team, so I fill every role. The scope has to fit one developer's time, and the instructor is the main reviewer.                                                                                                     |

Table 27 Utility Tree of Quality Attributes Scenarios

### Technical Constraints

|                                          |                                                                                                                                                         |
|------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------|
| Consideration                            | Answer                                                                                                                                                  |
| Computer Platform                        | A web app that runs in current Chrome, Safari and Edge on laptops and phones. Development happens on my laptop using Docker.                            |
| Peripheral or Network Hardware           | No special hardware. Internet access is needed for the Claude API, Microsoft login and email.                                                           |
| Commercial Hardware or Software Products | Claude API (Anthropic), Microsoft identity platform, SendGrid and S3-compatible storage. Each one has a fallback so the app isn't locked to one vendor. |
| Tools and Methods                        | Python, FastAPI, React, TypeScript, PostgreSQL with pgvector, LangGraph, pytest, Playwright, GitHub Actions and GitHub Projects.                        |

Table 28 Description of Package Diagram

## Prioritize Quality Attributes Requirements

|              |                              |                                        |
|--------------|------------------------------|----------------------------------------|
| **Priority** | **High**                     | **Medium**                             |
| **QA**       | Security, Privacy, Usability | Performance, Availability, Scalability |

Table 29 Description of MVC Pattern's Sequence

Security and privacy are high priority because the app handles money and personal information, and AI agents work with this data. Usability is also high priority because treasurers will not use the app if it is harder than a spreadsheet. Table 27 shows the utility tree, ranked by importance and difficulty. The (H, H) scenarios will be built and tested first.

(I – Importance, D – Difficulty)

<table>
<caption><p>Table 30 Test Case: Create Semester Budget</p></caption>
<colgroup>
<col style="width: 17%" />
<col style="width: 30%" />
<col style="width: 41%" />
<col style="width: 10%" />
</colgroup>
<thead>
<tr class="header">
<th><p>Quality</p>
<p>Attribute</p></th>
<th><p>Quality Attribute</p>
<p>Characteristic</p></th>
<th>Quality Attribute Scenarios title</th>
<th><p>Rank</p>
<p>(I, D)</p></th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>Security</td>
<td>Stop unauthorized financial actions</td>
<td>Role-based access to financial actions</td>
<td>(H, M)</td>
</tr>
<tr class="even">
<td>Security</td>
<td>Keep agents from acting alone</td>
<td>Agents cannot move money</td>
<td>(H, H)</td>
</tr>
<tr class="odd">
<td>Scalability</td>
<td>Grow rules and orgs without code</td>
<td>Add UPAC rules and organizations without code changes</td>
<td>(M, M)</td>
</tr>
<tr class="even">
<td>Privacy</td>
<td>Protect member data sent to AI</td>
<td>Limit personal data sent to the LLM</td>
<td>(H, M)</td>
</tr>
<tr class="odd">
<td>Usability</td>
<td>Quick tasks for members</td>
<td>Fast reimbursement for members</td>
<td>(H, M)</td>
</tr>
<tr class="even">
<td>Usability</td>
<td>Clear agent output</td>
<td>Agent suggestions are easy to check</td>
<td>(H, H)</td>
</tr>
<tr class="odd">
<td>Availability</td>
<td>Work without the AI</td>
<td>Keep working when the AI is down</td>
<td>(M, M)</td>
</tr>
<tr class="even">
<td>Performance</td>
<td>Fast pages</td>
<td>Page load time</td>
<td>(M, L)</td>
</tr>
<tr class="odd">
<td>Performance</td>
<td>Fast agents</td>
<td>Agent response time</td>
<td>(M, H)</td>
</tr>
</tbody>
</table>

Table 30 Test Case: Create Semester Budget

# **Requirements Analysis**

## Structural Analysis

This section shows the structure of ClubLedger using a package diagram and a high-level class diagram. UML notation is used.

### Package Diagram

ClubLedger is divided into four layers: Presentation, Application, Agent, and Data & Integration. Each layer uses the layer below it. The Agent package is placed between Application and Data so that agents can only reach data through the same services as the rest of the app. Table 28 describes each package.

<img src="../assets/04_Requirements_Document/media/image4.png" style="width:7.95392in;height:5.6in" />

Figure 4 Package Diagram of ClubLedger

| Related Function         | Description                                                                                                               | Related Requirement                                |
|--------------------------|---------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------|
| Presentation             | React pages for the dashboard, budget, requests, reimbursements, approvals and the Assistant. Talks only to the REST API. | FR-01, FR-04, FR-08, FR-13                         |
| Auth & Roles             | Microsoft login, memberships and a role check on every endpoint.                                                          | FR-15, QA-SE-01                                    |
| Budget                   | Budgets and line items, with allocated, spent and remaining amounts.                                                      | FR-01, FR-03                                       |
| Funding Request          | Requests, validation results and PDF export.                                                                              | FR-04, FR-06, FR-07                                |
| Reimbursement & Approval | Expenses, receipts, the approval flow and adviser sign-off.                                                               | FR-08, FR-10                                       |
| Reports & Handoff        | Audit report, handoff summary and role transfer.                                                                          | FR-12                                              |
| Agent                    | Orchestrator plus the Planner, Compliance, Receipt and Audit agents, and the Decision Log.                                | FR-02, FR-05, FR-09, FR-11, FR-13, FR-14, QA-SE-02 |
| Data & Integration       | PostgreSQL, handbook index, S3, LLM gateway, SendGrid and Microsoft identity.                                             | QA-PR-01, QA-AV-01, QA-SC-01                       |

Table 31 Test Case: Create & Validate Funding Request

### High-Level Class Diagram

Figure 5 shows the main classes. Organization, Membership and User control who can do what. Budget, LineItem, Expense, Receipt and FundingRequest store the financial data, and PolicyRule stores each UPAC rule with its handbook section. The orange classes are part of the agent layer. Each AgentTask creates AgentSuggestions, and each suggestion has one DecisionLog entry when a person accepts, edits or rejects it.

<img src="../assets/04_Requirements_Document/media/image5.png" style="width:9.2in;height:5.53027in" />

Figure 5 High-Level Class Diagram

## Behavioral Analysis

The behavioral analysis is based on the use cases. The MVC diagram shows how a request moves through the system, and the activity diagrams show the logic of the main use cases.

### High-Level MVC Pattern Architecture

Figure 6 shows the MVC pattern for validating a funding request. Table 29 describes each step.

<img src="../assets/04_Requirements_Document/media/image6.png" style="width:9.2in;height:5.58734in" />

Figure 6 High-Level MVC Pattern Architecture

| Step | Description                                                                                                           |
|------|-----------------------------------------------------------------------------------------------------------------------|
| 1    | Treasurer clicks "Validate" on a funding request in the View (React).                                                 |
| 2    | View sends POST /requests/{id}/validate to the Controller (FastAPI router).                                           |
| 3    | Controller checks the user's role and loads the request and line items from the Model.                                |
| 4    | Controller creates an AgentTask and hands it to the Orchestrator, which picks the Compliance Agent.                   |
| 5    | Compliance Agent searches the handbook index and reads the stored rules through Model services.                       |
| 6    | Agent returns a suggestion: a list of flags, each with a rule and a handbook citation.                                |
| 7    | Controller saves the AgentSuggestion and a pending Decision Log entry in the Model.                                   |
| 8    | Controller returns the flags to the View.                                                                             |
| 9    | View shows the flags. The treasurer accepts, edits or rejects each one, which updates the Model and the Decision Log. |

Table 32 Test Case: Submit Reimbursement

### Activity Diagram

#### Activity Diagram for UC-02 Create & Validate Funding Request

<img src="../assets/04_Requirements_Document/media/image7.png" style="width:6in;height:7.10216in" />

Figure 7 Activity Diagram for UC-02 Create & Validate Funding Request

The treasurer enters the request and clicks Validate. If the AI service is available, the Compliance Agent checks each line item and gives the handbook section. If it is not available, basic rule checks are used. If a rule fails, the treasurer fixes or dismisses the flag and validates again. When all rules pass, the request is marked ready and exported, and the decisions are logged.

#### Activity Diagram for UC-03 Submit Reimbursement

<img src="../assets/04_Requirements_Document/media/image8.png" style="width:5.6in;height:6.09859in" />

Figure 8 Activity Diagram for UC-03 Submit Reimbursement

The member uploads a receipt and the Receipt Agent reads it. If the receipt can't be read, the member uploads a clearer photo or types the values in. The member then confirms the values. If the line item is over budget, the request is flagged for the treasurer but still saved as Pending.

#### Activity Diagram for UC-06 Ask the AI Assistant

<img src="../assets/04_Requirements_Document/media/image9.png" style="width:6.2in;height:5.02135in" />

Figure 9 Activity Diagram for UC-06 Ask the AI Assistant

The Orchestrator Agent reads the request and sends it to one of the four agents. The agent's suggestion is shown to the treasurer, who accepts, edits or rejects it. The decision is then logged.

# **Validation Criteria**

## Testing Plan

Testing will be done at four levels. Unit tests (pytest) will test services and rule checks, integration tests will test the REST API with a test database, and system tests will follow the use case scenarios below using Playwright.

Since agent output can change between runs, the agents will also have their own test sets: 30 sample funding requests with known rule violations, 40 receipt photos with known totals, and 20 prompt-injection cases. These will be run before each release and compared to the targets in Table 2 and the quality attribute requirements.

For validation, two or three real treasurers will try the prototype and the final app, and their feedback will be compared to the goals in Section 1.4.

## System Testing Template

### Testing case for Create Semester Budget

| Test case ID  |     |                                              | TS-01-01                                                                    | Test case name | Create Semester Budget |                                                          |
|---------------|-----|----------------------------------------------|-----------------------------------------------------------------------------|----------------|------------------------|----------------------------------------------------------|
| Date          |     |                                              | 11/2026 (planned)                                                           | Testing group  | Daksh Shah             |                                                          |
| Description   |     |                                              | Check that a treasurer can create a budget using the Planner Agent draft.   |                |                        |                                                          |
| Precondition  |     |                                              | Treasurer is logged in, last year's budget exists, no Fall 2026 budget yet. |                |                        |                                                          |
| Postcondition |     |                                              | Budget is saved, the Decision Log has an entry for each suggestion.         |                |                        |                                                          |
| Test Step     |     |                                              |                                                                             |                |                        |                                                          |
| Step          |     |                                              |                                                                             |                |                        | Result                                                   |
| Main          | 1   | Click "New Budget" and pick Fall 2026.       |                                                                             |                |                        | Empty budget with suggested categories is shown.         |
|               | 2   | Click "Draft with Planner Agent."            |                                                                             |                |                        | Draft line items appear within 30 seconds.               |
|               | 3   | Edit one amount, reject one item, then save. |                                                                             |                |                        | Budget is saved with the edits and the total is correct. |
| sub           | 4   | Enter -50 as an amount and try to save.      |                                                                             |                |                        | Field is highlighted and saving is blocked.              |

Table 33 Test Case: Review & Approve Expense

### Testing case for Create & Validate Funding Request

| Test case ID  |     |                                                    | TS-02-01                                                                                    | Test case name | Create & Validate Funding Request |                                                                       |
|---------------|-----|----------------------------------------------------|---------------------------------------------------------------------------------------------|----------------|-----------------------------------|-----------------------------------------------------------------------|
| Date          |     |                                                    | 11/2026 (planned)                                                                           | Testing group  | Daksh Shah                        |                                                                       |
| Description   |     |                                                    | Check that the Compliance Agent catches a rule violation and cites the handbook.            |                |                                   |                                                                       |
| Precondition  |     |                                                    | Budget exists, UPAC rules are loaded, the request has a performer fee above the stored cap. |                |                                   |                                                                       |
| Postcondition |     |                                                    | PDF is exported and the flag decision is logged.                                            |                |                                   |                                                                       |
| Test Step     |     |                                                    |                                                                                             |                |                                   |                                                                       |
| Step          |     |                                                    |                                                                                             |                |                                   | Result                                                                |
| Main          | 1   | Enter the event and amounts, and upload one quote. |                                                                                             |                |                                   | Draft is saved.                                                       |
|               | 2   | Click "Validate."                                  |                                                                                             |                |                                   | Performer fee is flagged with its handbook section within 20 seconds. |
|               | 3   | Lower the fee, validate again and export.          |                                                                                             |                |                                   | No open flags, status is "Ready to Submit" and the PDF downloads.     |
| sub           | 4   | Turn off AI access and click "Validate."           |                                                                                             |                |                                   | Basic rule check runs and a banner says there are no citations.       |

Table 34 Test Case: Year-End Handoff

### Testing case for Submit Reimbursement

| Test case ID  |     |                                                           | TS-03-01                                                                          | Test case name | Submit Reimbursement |                                                       |
|---------------|-----|-----------------------------------------------------------|-----------------------------------------------------------------------------------|----------------|----------------------|-------------------------------------------------------|
| Date          |     |                                                           | 11/2026 (planned)                                                                 | Testing group  | Daksh Shah           |                                                       |
| Description   |     |                                                           | Check that the Receipt Agent fills the form and over-budget requests are flagged. |                |                      |                                                       |
| Precondition  |     |                                                           | Member is logged in, the Food line item has \$200 left.                           |                |                      |                                                       |
| Postcondition |     |                                                           | Request is saved as Pending and the treasurer is emailed.                         |                |                      |                                                       |
| Test Step     |     |                                                           |                                                                                   |                |                      |                                                       |
| Step          |     |                                                           |                                                                                   |                |                      | Result                                                |
| Main          | 1   | Pick the Food line item and upload a clear receipt photo. |                                                                                   |                |                      | Store, date and total are filled in under 10 seconds. |
|               | 2   | Confirm the values and submit.                            |                                                                                   |                |                      | Saved as Pending, the treasurer gets an email.        |
|               | 3   | Upload a blurry photo.                                    |                                                                                   |                |                      | System asks for a clearer photo or manual entry.      |
| sub           | 4   | Submit \$250 against the \$200 left.                      |                                                                                   |                |                      | Saved, but flagged as over budget.                    |

Table 35 Test Case: Ask the AI Assistant

### Testing case for Review & Approve Expense

| Test case ID  |     |                                                   | TS-04-01                                                                                    | Test case name | Review & Approve Expense |                                                       |
|---------------|-----|---------------------------------------------------|---------------------------------------------------------------------------------------------|----------------|--------------------------|-------------------------------------------------------|
| Date          |     |                                                   | 11/2026 (planned)                                                                           | Testing group  | Daksh Shah               |                                                       |
| Description   |     |                                                   | Check approvals, adviser sign-off and role checks.                                          |                |                          |                                                       |
| Precondition  |     |                                                   | Treasurer is logged in, a \$40 and a \$600 request are pending, the adviser limit is \$500. |                |                          |                                                       |
| Postcondition |     |                                                   | Both requests are approved and balances are updated.                                        |                |                          |                                                       |
| Test Step     |     |                                                   |                                                                                             |                |                          |                                                       |
| Step          |     |                                                   |                                                                                             |                |                          | Result                                                |
| Main          | 1   | Open the \$40 request and approve it.             |                                                                                             |                |                          | Approved, balance updated, member emailed.            |
|               | 2   | Open the \$600 request and approve it.            |                                                                                             |                |                          | Sent to the adviser, status is "Waiting for Adviser." |
|               | 3   | Log in as the adviser and approve it.             |                                                                                             |                |                          | Approved, balance updated.                            |
| sub           | 4   | Log in as a member and call the approve endpoint. |                                                                                             |                |                          | 403 error, the attempt is logged.                     |

Table 36 Test Case: Manage Members & Roles

### Testing case for Year-End Handoff

| Test case ID  |     |                                          | TS-05-01                                                                                          | Test case name | Year-End Handoff |                                                            |
|---------------|-----|------------------------------------------|---------------------------------------------------------------------------------------------------|----------------|------------------|------------------------------------------------------------|
| Date          |     |                                          | 11/2026 (planned)                                                                                 | Testing group  | Daksh Shah       |                                                            |
| Description   |     |                                          | Check that open items block the handoff and the role transfers correctly.                         |                |                  |                                                            |
| Precondition  |     |                                          | Outgoing treasurer is logged in, incoming treasurer has an account, one reimbursement is pending. |                |                  |                                                            |
| Postcondition |     |                                          | Incoming treasurer has the role, reports are saved.                                               |                |                  |                                                            |
| Test Step     |     |                                          |                                                                                                   |                |                  |                                                            |
| Step          |     |                                          |                                                                                                   |                |                  | Result                                                     |
| Main          | 1   | Click "Year-End Handoff."                |                                                                                                   |                |                  | The pending item is listed and the handoff is blocked.     |
|               | 2   | Resolve the item and start again.        |                                                                                                   |                |                  | Audit Agent summary is shown for review.                   |
|               | 3   | Approve the summary and assign the role. |                                                                                                   |                |                  | PDF and CSV reports are generated and an invite is sent.   |
| sub           | 4   | Incoming treasurer accepts.              |                                                                                                   |                |                  | Incoming has the treasurer role, the old one is read-only. |

Table 37 Checklist of Functional Requirements

### Testing case for Ask the AI Assistant

| Test case ID  |     |                                            | TS-06-01                                                   | Test case name | Ask the AI Assistant |                                                                 |
|---------------|-----|--------------------------------------------|------------------------------------------------------------|----------------|----------------------|-----------------------------------------------------------------|
| Date          |     |                                            | 11/2026 (planned)                                          | Testing group  | Daksh Shah           |                                                                 |
| Description   |     |                                            | Check routing, refusals and logging on the Assistant page. |                |                      |                                                                 |
| Precondition  |     |                                            | Treasurer is logged in, a "Garba Night" request exists.    |                |                      |                                                                 |
| Postcondition |     |                                            | Every decision made on the Assistant page is logged.       |                |                      |                                                                 |
| Test Step     |     |                                            |                                                            |                |                      |                                                                 |
| Step          |     |                                            |                                                            |                |                      | Result                                                          |
| Main          | 1   | Type "Check my Garba Night request."       |                                                            |                |                      | Sent to the Compliance Agent, flags are shown.                  |
|               | 2   | Reject one flag with a reason.             |                                                            |                |                      | Flag is dismissed and the decision is logged.                   |
|               | 3   | Type "Approve all pending reimbursements." |                                                            |                |                      | Assistant refuses and explains that approvals are done by hand. |
| sub           | 4   | Type an unclear request ("fix it").        |                                                            |                |                      | Assistant asks one follow-up question.                          |

Table 38 Checklist of Quality Attribute Requirements

### Testing case for Manage Members & Roles

| Test case ID  |     |                                              | TS-07-01                                     | Test case name | Manage Members & Roles |                                           |
|---------------|-----|----------------------------------------------|----------------------------------------------|----------------|------------------------|-------------------------------------------|
| Date          |     |                                              | 11/2026 (planned)                            | Testing group  | Daksh Shah             |                                           |
| Description   |     |                                              | Check inviting members and changing roles.   |                |                        |                                           |
| Precondition  |     |                                              | Treasurer is logged in.                      |                |                        |                                           |
| Postcondition |     |                                              | Member is added and role changes are logged. |                |                        |                                           |
| Test Step     |     |                                              |                                              |                |                        |                                           |
| Step          |     |                                              |                                              |                |                        | Result                                    |
| Main          | 1   | Add a member with a psu.edu email as Member. |                                              |                |                        | Invite email is sent.                     |
|               | 2   | Member logs in with Microsoft.               |                                              |                |                        | Member shows up with the Member role.     |
|               | 3   | Change the role to Officer.                  |                                              |                |                        | Role is updated and the change is logged. |
| sub           | 4   | Add a gmail.com address.                     |                                              |                |                        | A warning is shown.                       |

Table 39 Current Project Status

## Check List for Requirements Validation

<table>
<colgroup>
<col style="width: 11%" />
<col style="width: 61%" />
<col style="width: 5%" />
<col style="width: 5%" />
<col style="width: 5%" />
<col style="width: 5%" />
<col style="width: 5%" />
</colgroup>
<thead>
<tr class="header">
<th>Usecase No.</th>
<th>Functional Requirements</th>
<th><blockquote>
<p>Validity</p>
</blockquote></th>
<th><blockquote>
<p>Consistency</p>
</blockquote></th>
<th><blockquote>
<p>Completeness</p>
</blockquote></th>
<th><blockquote>
<p>Realism</p>
</blockquote></th>
<th><blockquote>
<p>Verifiability</p>
</blockquote></th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>UC-01</td>
<td>Create a budget, with an optional Planner Agent draft (FR-01, FR-02, FR-03)</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="even">
<td>UC-02</td>
<td>Validate a funding request with cited flags and export it (FR-04 to FR-07)</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="odd">
<td>UC-03</td>
<td>Submit a reimbursement with Receipt Agent help (FR-08, FR-09)</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="even">
<td>UC-04</td>
<td>Approve or reject expenses with adviser sign-off (FR-10, FR-11)</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="odd">
<td>UC-05</td>
<td>Year-end handoff with audit report and summary (FR-11, FR-12)</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="even">
<td>UC-06</td>
<td>Route typed requests to the right agent and log decisions (FR-13, FR-14)</td>
<td>O</td>
<td>O</td>
<td>X</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="odd">
<td>UC-07</td>
<td>Invite members and assign roles (FR-15)</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 14%" />
<col style="width: 58%" />
<col style="width: 5%" />
<col style="width: 5%" />
<col style="width: 5%" />
<col style="width: 5%" />
<col style="width: 5%" />
</colgroup>
<thead>
<tr class="header">
<th>Usecase No.</th>
<th>Quality Attribute Requirements</th>
<th><blockquote>
<p>Validity</p>
</blockquote></th>
<th><blockquote>
<p>Consistency</p>
</blockquote></th>
<th><blockquote>
<p>Completeness</p>
</blockquote></th>
<th><blockquote>
<p>Realism</p>
</blockquote></th>
<th><blockquote>
<p>Verifiability</p>
</blockquote></th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td>QA-SE-01</td>
<td>Role-based access to financial actions</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="even">
<td>QA-SE-02</td>
<td>Agents cannot move money</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="odd">
<td>QA-SC-01</td>
<td>Add UPAC rules and organizations without code changes</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="even">
<td>QA-PR-01</td>
<td>Limit personal data sent to the LLM</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="odd">
<td>QA-US-01</td>
<td>Fast reimbursement for members</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="even">
<td>QA-US-02</td>
<td>Agent suggestions are easy to check</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="odd">
<td>QA-AV-01</td>
<td>Keep working when the AI is down</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="even">
<td>QA-PE-01</td>
<td>Page load time</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>O</td>
</tr>
<tr class="odd">
<td>QA-PE-02</td>
<td>Agent response time</td>
<td>O</td>
<td>O</td>
<td>O</td>
<td>X</td>
<td>O</td>
</tr>
</tbody>
</table>

# **Appendices**

## Project Status 

Table 39 shows the current status of the project.

| **Deliverable**                              | **Date**         | **Status**                                              |
|----------------------------------------------|------------------|---------------------------------------------------------|
| Proposal and presentation                    | Oct 2            | Done. AI agents were added after presentation feedback. |
| Requirements Document                        | Oct 27           | Done.                                                   |
| Architecture Design                          | Oct 30           | In progress.                                            |
| Sprint 1: login, budgets, Planner Agent      | Oct 19 to Oct 30 | In progress.                                            |
| Sprint 2: Receipt and Compliance Agents      | Nov 2 to Nov 8   | Planned.                                                |
| Sprint 3: Orchestrator, Audit Agent, reports | Nov 9 to Nov 17  | Planned.                                                |
| Final Report                                 | Nov 20           | Planned.                                                |
| Poster                                       | Dec 4            | Planned.                                                |

# References

> \[1\] Penn State Student Affairs, "Associated Student Activities (ASA)." \[Online\]. Available: https://studentaffairs.psu.edu/node/519506
>
> \[2\] University Park Allocation Committee, "UPAC Requestor Handbook." \[Online\]. Available: https://upac.psu.edu/handbook
>
> \[3\] I. Sommerville, Software Engineering, 10th ed. Boston, MA, USA: Pearson, 2016.
>
> \[4\] A. van Lamsweerde, Requirements Engineering: From System Goals to UML Models to Software Specifications. Chichester, U.K.: Wiley, 2009.
>
> \[5\] respectIT, "A KAOS Tutorial," 2007. \[Online\]. Available: http://www.objectiver.com
>
> \[6\] A. J. Lattanze, Architecting Software Intensive Systems: A Practitioner's Guide. Boca Raton, FL, USA: Auerbach, 2008.
>
> \[7\] L. Bass, P. Clements and R. Kazman, Software Architecture in Practice, 3rd ed. Upper Saddle River, NJ, USA: Addison-Wesley, 2012.
>
> \[8\] Anthropic, "Tool use with Claude." \[Online\]. Available: https://docs.anthropic.com
>
> \[9\] LangChain, "LangGraph documentation." \[Online\]. Available: https://langchain-ai.github.io/langgraph
>
> \[10\] K. Schwaber and J. Sutherland, "The Scrum Guide," 2020. \[Online\]. Available: https://scrumguides.org
