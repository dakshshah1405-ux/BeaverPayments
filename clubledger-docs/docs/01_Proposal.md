Version: 0.1v

Submission: 10/02/2026

| Software Engineering Project, Fall 2026 |
|-----------------------------------------|
| **Proposal Document**                   |
| Project Name: ClubLedger                |

Instructor: Dr. Irish Singh

Team 1 (Individual)

> dms8380 – Daksh

**Revision**

| **Version** | **Date**   | **Description**                                                                                                                                                |
|-------------|------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| V0.1        | 10/02/2026 | This is the first proposal paper to present the motivation, problem, approach, and team solution. This document includes the project plan for the development. |

**Table Revision**

**Terminology**

| **Term**    | **Description**                                                                                                                                                |
|-------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| ASA         | Associated Student Activities. The Penn State office that holds and manages the bank accounts of recognized student organizations at University Park.          |
| UPAC        | University Park Allocation Committee. The student committee that gives organizations funding for events, travel, and equipment from the Student Initiated Fee. |
| Line Item   | One category in a budget (for example food, venue, or travel) with an approved dollar amount.                                                                  |
| Policy Rule | A funding requirement, such as a spending cap or a deadline, stored in ClubLedger so the system can check requests against it automatically.                   |

**Table Terminology**

- **Introduction**

ClubLedger is a web application that helps Penn State student organizations manage their money. It lets treasurers plan budgets, prepare UPAC funding requests, track spending against what was approved, and keep receipts in one place. This document covers why the project is needed, how I plan to build it, and the schedule for the semester.

- **Background**

At University Park, more than 1,000 recognized student organizations keep their accounts with Associated Student Activities (ASA) \[1\]. Organizations can request funding from UPAC for events, travel, and equipment. When a request is approved, UPAC sends ASA a letter listing the approved line items, and funded organizations can be audited to confirm the money was spent as approved \[1\]. Requests also have to follow the rules and caps in the UPAC Requestor Handbook \[2\].

Most treasurers handle all of this with personal spreadsheets, email threads, and PDF forms. Officers usually change every year, so much of this knowledge is lost each time.

- **Motivation**

I am the treasurer of the South Asian Student Association (SASA), so I deal with this process directly. Common problems include checking whether a cost goes over a funding cap, matching receipts to the right line item, chasing members for reimbursement paperwork, and rebuilding last year's budget from old files. Small mistakes can lead to denied requests or students paying out of pocket. Since hundreds of organizations go through the same process, a simple shared tool would save a lot of time and prevent errors.

- **Problem Statement**

Student organizations have no single tool that connects budgeting, funding requests, expense tracking, and receipts. Because of this, treasurers overspend line items without noticing, submit requests that break funding rules, lose receipts needed for reimbursement, and hand incomplete records to the next officer.

- **Idea Proposal**

I propose building ClubLedger, a shared online workspace for each organization's finances that checks funding requests against UPAC rules before they are submitted.

- **Objective**

The goals of this project are to:

**1.** Give each organization one place to store budgets, expenses, and receipts, with access based on role.

**2.** Show approved, spent, and remaining amounts for every line item in real time.

**3.** Automatically check funding requests against rules such as spending caps and deadlines.

**4.** Support reimbursements where members upload receipts and the treasurer or adviser approves them.

**5.** Export audit-ready reports and a handoff package for new officers.

- **Proposed Idea**

ClubLedger will have three types of users. Treasurers and officers create budgets, build funding requests, and log expenses. Members submit reimbursement requests with receipt photos. Faculty advisers review and approve expenses.

Users interact with a web client, which talks to a REST API. The API stores data in a PostgreSQL database and sends requests to a policy engine that checks them against stored UPAC rules. ClubLedger will not connect directly to ASA or UPAC systems. Instead, it generates request packets and reports that officers submit through the official channels. The context diagram below shows how these parts fit together.

<img src="../assets/01_Proposal/media/image1.png" style="width:6.25in;height:3.89327in" />

**Figure Platform Context Diagram**

- **Approach**

I will use an Agile approach with three two-week sprints, organized around the course phases (proposal, requirements, design, and demonstration). I will gather requirements by reviewing the UPAC handbook and talking with other treasurers, then write them as use cases and user stories. Each sprint ends with a working feature set that I test and review before moving on. All work is tracked on a GitHub Projects board.

- **Technical Solutions**

The frontend will be built with React and TypeScript. The backend will use Python with FastAPI, and data will be stored in PostgreSQL. Receipts will be saved in S3-compatible file storage. Users will sign in with OAuth 2.0, and every endpoint will use role-based access control. Docker will keep the development setup consistent, and GitHub Actions will run automated tests with pytest and Playwright on every push.

- **Expected results**

By the final demonstration, ClubLedger should let a treasurer create an organization, build a budget with line items, check a funding request against at least ten rules, approve member reimbursements, and export an audit report. I am aiming for at least 80% backend test coverage and plan to test the app with two or three real student organizations to get usability feedback.

- **Business Plan**

| **Phase**     | **Main Event**                   | **Date**   | **Artifacts**                       |
|---------------|----------------------------------|------------|-------------------------------------|
| Proposal      | Submitting Proposal Document     | 10/02/2026 | Proposal Document                   |
| Requirements  | Submitting Requirements document | 10/23/2026 | Requirements Document               |
| Design        | Submitting Final Design Document | 11/06/2026 | Detail Design Document              |
| Demonstration | Demonstration of the products    | 12/11/2026 | Final Product, Poster, Final Report |

**Table Business Plan**

After the demonstration, products will be shared in the GitHub in order to apply for APIs as Open Source. The APIs will include authentication, organizations and members, budgets and line items, expenses and receipts, funding requests, policy validation, and reports.

- **Risk Analysis**

This Document does not contain a comprehensive set of risks however we think its importance to identify key risks at this early stage.

| **No.** | **Possible risks**                                                                                                              | **Probability** | **Effects**  |
|---------|---------------------------------------------------------------------------------------------------------------------------------|-----------------|--------------|
|         | **Prevention Measures**                                                                                                         |                 |              |
| 1       | Since I am working alone, falling behind during exam weeks or illness directly delays the whole project.                        | High            | Serious      |
|         | Keep one buffer week before the demo, track tasks on a GitHub Projects board, and finish must-have features first.              |                 |              |
| 2       | Scope creep from adding extra features like ticketing or sponsorship tracking.                                                  | Moderate        | Serious      |
|         | Lock the MVP feature list in the Requirements Document and move new ideas to a post-demo backlog.                               |                 |              |
| 3       | UPAC funding rules are misread or change during the semester, so the checks give wrong results.                                 | Moderate        | Tolerable    |
|         | Store rules as editable data instead of hard-coding them, link each rule to its handbook section, and label checks as advisory. |                 |              |
| 4       | Financial records or receipt files are exposed to the wrong users.                                                              | Low             | Catastrophic |
|         | Use role-based access on every endpoint, HTTPS only, and never store bank or card numbers.                                      |                 |              |

**Table Risk Analysis**

- **Project Roles**

| **Name** | **Role for process**                  | **Role for development**                         |
|----------|---------------------------------------|--------------------------------------------------|
| Daksh    | Project Manager                       | Backend Developer (API, database, policy engine) |
| Daksh    | Requirements and Documentation Lead   | Frontend Developer (React UI, dashboards)        |
| Daksh    | Quality Assurance and Release Manager | Tester and DevOps (test suites, CI, deployment)  |

**Table Project Role**

- **Project Plan**

Below figure represent the Gantt Chart about the project. This plan can be modifiable based on the risk management or Main Event with Stakeholders.

<img src="../assets/01_Proposal/media/image2.png" style="width:6.5in;height:3.03733in" />

**References**

\[1\] Penn State Student Affairs, "Associated Student Activities (ASA)." \[Online\]. Available: https://studentaffairs.psu.edu/node/519506

\[2\] University Park Allocation Committee, "UPAC Requestor Handbook." \[Online\]. Available: https://upac.psu.edu/handbook

\[3\] I. Sommerville, Software Engineering, 10th ed. Boston, MA, USA: Pearson, 2016.

\[4\] K. Schwaber and J. Sutherland, "The Scrum Guide," 2020. \[Online\]. Available: https://scrumguides.org

\[5\] FastAPI, "FastAPI Documentation." \[Online\]. Available: https://fastapi.tiangolo.com
