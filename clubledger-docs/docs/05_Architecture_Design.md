Version: 1.2v

Submission Date: 10/30/2026

|                                         |
|-----------------------------------------|
| Software Engineering Project, Fall 2026 |
| **FINAL Document**                      |
| Project Name: ClubLedger                |

Instructor: Prof. Irish Singh

Team 1 (Individual): dms8380 Daksh Shah

# **Revision**

|             |            |                                                                                                                                                 |
|-------------|------------|-------------------------------------------------------------------------------------------------------------------------------------------------|
| **Version** | **Date**   | **Description**                                                                                                                                 |
| V1.0        | 10/02/2026 | First proposal document. It presents the motivation, problem, approach and project plan for ClubLedger.                                         |
| V1.1        | 10/27/2026 | Requirements document. Adds the multi-agent design, goal model, use cases, quality attributes and analysis models.                              |
| V1.2        | 10/30/2026 | Architecture design document. Adds the deployment, package, layered and call-return views, plus class and sequence diagrams for every use case. |

# **Terminology**

|                    |                                                                                                                                                                  |
|--------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Term**           | **Description**                                                                                                                                                  |
| ClubLedger         | The web app built in this project. It helps Penn State student organizations manage budgets, UPAC funding requests and reimbursements, with help from AI agents. |
| UPAC               | University Park Allocation Committee. The student committee that funds organization events, travel and equipment. \[1\]                                          |
| AI Agent           | A program built on a large language model that can call tools to finish one task and return a suggestion.                                                        |
| Orchestrator Agent | The agent that reads a user request and routes it to the Planner, Receipt, Compliance or Audit Agent.                                                            |
| MVC                | Model-View-Controller. A pattern that splits the user interface (View), request handling (Controller) and data (Model).                                          |
| DAO / Repository   | Data Access Object. A class that reads and writes one kind of record in the database so services do not write SQL directly.                                      |
| FastAPI            | A Python web framework used for the ClubLedger REST API. Its router plays the same role as the Dispatcher Servlet in Spring.                                     |
| LangGraph          | A Python library for building agent workflows as graphs of steps. Used for the Orchestrator and specialist agents. \[3\]                                         |
| pgvector           | A PostgreSQL extension that stores text embeddings so the Compliance Agent can search the UPAC handbook.                                                         |

# **Project Overview** **& Description**

## Objective

The objectives of this architecture design are as follows:

> 1\. Show how ClubLedger is deployed: the browser client, the cloud server, the database and the outside services it talks to.
>
> 2\. Split the system into packages and layers so each use case maps to clear services and data access objects.
>
> 3\. Show how a request moves through the system at run time using the call-return (MVC) style.
>
> 4\. Give a class diagram and a sequence diagram for every use case (UC-01 to UC-07).

## Project Description

ClubLedger is a web app for student organization treasurers at Penn State. It keeps budgets, UPAC funding requests, receipts and approvals in one place. Members submit reimbursements, treasurers review them, and the faculty adviser signs off on large expenses.

After the proposal feedback, ClubLedger was designed as a multi-agent system. An Orchestrator Agent reads what the user asks for and sends it to one of four specialist agents. The Planner Agent drafts budgets, the Receipt Agent reads receipt photos, the Compliance Agent checks requests against UPAC rules, and the Audit Agent finds problems and writes the year-end summary. The agents can only suggest. A person accepts or rejects each suggestion, and the decision is saved in the Decision Log.

# **Design Phase**

1.  **Architecture**

In this section, the architecture of ClubLedger is shown from three perspectives, following the views suggested by CMU \[4\]\[5\]. The physical perspective shows where each part runs, the static perspective shows how the code is grouped into packages and layers, and the dynamic perspective shows how the parts talk to each other at run time.

### Physical Perspective

#### Deployment Style Allocation View

<img src="../assets/05_Architecture_Design/media/image8.png" style="width:6.2in;height:4.23175in" />

Figure 1 Deployment Diagram of ClubLedger

This diagram shows the deployment style view in the physical perspective. ClubLedger is a web app, so there is nothing to install on the user side. Everything runs on one cloud host using Docker Compose.

In Figure 1, there are three environments. In the client environment, a treasurer, member or adviser opens the React web app in a browser on a laptop or phone. The cloud host has a web server (Nginx) that serves the React build and forwards API calls, an app server that runs FastAPI and the LangGraph agent runtime in one Python container, a PostgreSQL database with the pgvector extension, and an S3 bucket for receipt images and exported PDFs.

The external services are Microsoft Entra ID for Penn State login, the Claude API that the agents call, and SendGrid for email notifications. All traffic outside the host uses HTTPS. Inside the host, Nginx talks to FastAPI on port 8000 and FastAPI talks to PostgreSQL on port 5432.

### Static Perspective

#### Uses Style Module View

<img src="../assets/05_Architecture_Design/media/image9.png" style="width:6.2in;height:4.92064in" />

Figure 2 Package Diagram with Uses Style

Figure 2 shows the package diagram with the uses style view. The packages are split by platform: the React Web App and the Python FastAPI server. Each server package holds the functions needed for one area of the use cases, and the Agent Package holds the Orchestrator and the four specialist agents.

The API Client Package in the web app uses all of the server packages through REST calls. The Member, Budget, Funding Request, Reimbursement, Approval and Report packages each use the Common Package for role checks, email and file storage.

The Budget, Funding Request, Reimbursement, Approval, Report and Assistant packages use the Agent Package when they need a suggestion. For example, ValidateRequest uses the ComplianceAgent and UploadReceipt uses the ReceiptAgent. The Agent Package only returns suggestions and does not change data itself.

### Layer view

I organized the server side with a layer style view based on Service Oriented Architecture (SOA). There are three layers, and each layer only uses the layer right below it. The layer view is shown in Figure 3.

<img src="../assets/05_Architecture_Design/media/image10.png" style="width:6.2in;height:4.52698in" />

Figure 3 Layered Architecture View

The business layer holds the seven use cases from the requirements phase. Each use case is done when the services it uses are done. The service layer has normal services, like BudgetService and ApprovalService, and agent services, like the PlannerAgent and ComplianceAgent. A use case can use both. For example, UC-02 uses RequestService to save the request and ComplianceAgent to check it. UC-06, the AI Assistant, uses the Orchestrator, which then reaches the other agents.

The data access layer is at the bottom. Each DAO does one kind of operation (C, R, U or D) on one table, like Request DAO-C for creating a funding request. Services call these DAOs instead of writing SQL. The Decision DAO-C is used by every agent service, because every suggestion and the human decision on it must be written to the Decision Log.

## Dynamic Perspective

### Dynamic Perspective

#### Call-Return Style Command and Control View

I drew the command and control view using the call-return style to show how the modules from the static perspective connect and work at run time. Each process talks to the others through HTTPS connections and data access connections, and the components on the server side call each other with call-return.

In Figure 4, the FastAPI router is used as the event bus connector, like the Dispatcher Servlet in the Spring sample. It matches each URL to the right controller.

The React Web App is the View. It connects to the server on port 443 with HTTPS. Each controller calls its service, and each service calls its repository, which talks to PostgreSQL on port 5432. The Assistant Controller calls the Orchestrator, and the other services can also call the agents directly when they need a suggestion. The agents are the only part that calls the Claude API.

<img src="../assets/05_Architecture_Design/media/image11.png" style="width:6.2in;height:4.6254in" />

Figure 4 Call-Return Style Command and Control View Architecture

HTTPS is used for all traffic between the browser and the server, and between the server and the outside services (Claude API, S3 and SendGrid). Inside the server, almost all data flow happens with call-return between components, and the result goes back up the same path to the View.

## Model Perspective (Static Design)

### Detail Class Diagram

In this section, I present a detail class diagram for each use case. Each diagram follows the packages from the architecture view and shows the Controller, Service, Agent and Model classes in the MVC pattern. The View is the React web app and is not shown here. Agent classes are colored orange.

#### UC-01 Create Semester Budget

<img src="../assets/05_Architecture_Design/media/image12.png" style="width:6.2in;height:2.85397in" />

Figure 5 Class Diagram: UC-01 Create Semester Budget

BudgetController handles the budget pages. BudgetService asks the PlannerAgent for a draft based on last year, and a Budget is made of many LineItems. BudgetRepository saves the budget.

#### UC-02 Create & Validate Funding Request

<img src="../assets/05_Architecture_Design/media/image13.png" style="width:6.2in;height:3.14921in" />

Figure 6 Class Diagram: UC-02 Create & Validate Funding Request

RequestService calls the ComplianceAgent, which reads PolicyRules and returns Flags. Each Flag points to the rule it breaks. PdfExporter makes the PDF once there are no open flags.

#### UC-03 Submit Reimbursement

<img src="../assets/05_Architecture_Design/media/image14.png" style="width:6.2in;height:2.99962in" />

Figure 7 Class Diagram: UC-03 Submit Reimbursement

ReimburseService stores the receipt image with StorageClient and asks the ReceiptAgent to read it. Each Expense has one Receipt. Notifier emails the treasurer when a new request comes in.

#### UC-04 Review & Approve Expense

<img src="../assets/05_Architecture_Design/media/image15.png" style="width:6.2in;height:2.95238in" />

Figure 8 Class Diagram: UC-04 Review & Approve Expense

ApprovalService records each decision as an Approval. It reads the adviser limit from Organization to decide if Adviser Sign-off is needed, so an Expense can have up to two approvals. The AuditAgent flags duplicates and over-budget items.

#### UC-05 Year-End Handoff

<img src="../assets/05_Architecture_Design/media/image16.png" style="width:6.2in;height:2.95238in" />

Figure 9 Class Diagram: UC-05 Year-End Handoff

HandoffService builds the AuditReport, asks the AuditAgent to write the HandoffSummary, and updates Membership to move the treasurer role and make the old treasurer read-only.

#### UC-06 Ask the AI Assistant

<img src="../assets/05_Architecture_Design/media/image17.png" style="width:6.2in;height:3.29486in" />

Figure 10 Class Diagram: UC-06 Ask the AI Assistant

OrchestratorAgent creates an AgentTask and routes it to one of four agents. All agents extend BaseAgent. Each task produces AgentSuggestions, and the human decision is saved in the DecisionLog.

#### UC-07 Manage Members & Roles

<img src="../assets/05_Architecture_Design/media/image18.png" style="width:6.2in;height:2.80279in" />

Figure 11 Class Diagram: UC-07 Manage Members & Roles

MemberService handles invites and role changes. AuthService logs users in with Microsoft and checks roles. A User can have Memberships in many Organizations, each with its own role.

Each package has a Controller class, and the Controller is responsible for the functions in that package. Every Controller has two common variables: request, which holds the validated input from the HTTP request, and currentUser, which holds the logged-in user so roles can be checked. Methods in each Controller call the Service, and the Service calls the agents and the repository. Agents return suggestions only and never save changes on their own.

## Controller Perspective (Dynamic Design)

### Sequence Diagram

The following sequence diagrams use the classes defined in the previous section, one for each use case. They use the normal UML sequence diagram notation, so a legend is skipped.

In every diagram, the React web app sends a request, the FastAPI router finds the matching controller, and the controller uses the service, agent and repository (DAO) to work with the data. The result goes back to the controller and is shown in the View.

#### UC-01 Create Semester Budget

<img src="../assets/05_Architecture_Design/media/image19.png" style="width:6.2in;height:4.49549in" />

Figure 12 Sequence Diagram: UC-01 Create Semester Budget

The service loads last year's spending and asks the Planner Agent for a draft. The treasurer edits the draft and saves it, and each accepted or rejected line is logged.

#### UC-02 Create & Validate Funding Request

<img src="../assets/05_Architecture_Design/media/image20.png" style="width:6.2in;height:5.34184in" />

Figure 13 Sequence Diagram: UC-02 Create & Validate Funding Request

The Compliance Agent searches the handbook and calls the Claude API to check the request. The treasurer fixes or dismisses each flag, and the request becomes Ready to Submit only when no flags are open.

#### UC-03 Submit Reimbursement

<img src="../assets/05_Architecture_Design/media/image21.png" style="width:6.2in;height:4.69232in" />

Figure 14 Sequence Diagram: UC-03 Submit Reimbursement

The receipt photo is stored in S3 and read by the Receipt Agent. The member confirms the values, and the expense is saved as Pending and the treasurer gets an email.

#### UC-04 Review & Approve Expense

<img src="../assets/05_Architecture_Design/media/image22.png" style="width:6.2in;height:4.16089in" />

Figure 15 Sequence Diagram: UC-04 Review & Approve Expense

The Audit Agent flags issues on pending expenses. When the treasurer approves, the expense is locked so two officers cannot approve it at the same time. Large expenses wait for adviser sign-off.

#### UC-05 Year-End Handoff

<img src="../assets/05_Architecture_Design/media/image23.png" style="width:6.2in;height:4.92851in" />

Figure 16 Sequence Diagram: UC-05 Year-End Handoff

Handoff can start only when nothing is pending. The Audit Agent drafts the summary, the outgoing treasurer approves it, and the incoming treasurer accepts the role.

#### UC-06 Ask the AI Assistant

<img src="../assets/05_Architecture_Design/media/image24.png" style="width:6.2in;height:4.81041in" />

Figure 17 Sequence Diagram: UC-06 Ask the AI Assistant

The Orchestrator classifies the request, checks that the user's role allows it, and passes it to a specialist agent. The suggestion is only applied after the user accepts it, and the decision is logged.

#### UC-07 Manage Members & Roles

<img src="../assets/05_Architecture_Design/media/image25.png" style="width:6.2in;height:4.49549in" />

Figure 18 Sequence Diagram: UC-07 Manage Members & Roles

Only the treasurer can invite members or change roles. The member joins by logging in with their Penn State account, and every role change is logged.

# References

> \[1\] University Park Allocation Committee, "UPAC Requestor Handbook." \[Online\]. Available: https://upac.psu.edu/handbook
>
> \[2\] Anthropic, "Tool use with Claude." \[Online\]. Available: https://docs.anthropic.com
>
> \[3\] LangChain, "LangGraph documentation." \[Online\]. Available: https://langchain-ai.github.io/langgraph
>
> \[4\] A. J. Lattanze, Architecting Software Intensive Systems: A Practitioner's Guide. Boca Raton, FL, USA: Auerbach, 2008.
>
> \[5\] L. Bass, P. Clements and R. Kazman, Software Architecture in Practice, 3rd ed. Upper Saddle River, NJ, USA: Addison-Wesley, 2012.
>
> \[6\] FastAPI, "FastAPI documentation." \[Online\]. Available: https://fastapi.tiangolo.com
