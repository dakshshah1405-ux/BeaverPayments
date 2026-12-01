**CMPSC 320: Software Engineering**

**Assignment 05: Goal Model and Use Cases for ClubLedger**

Daksh Shah (dms8380) \| Dr. Irish Singh

In Assignment 04 I wrote five scenarios for ClubLedger, the budget and funding tool from my proposal. Here I link those scenarios to goals using a KAOS goal model, then write a use case for each core feature. Doing this helped me find a few requirements the scenarios missed (listed at the end).

**1. Goal Model**

<img src="../assets/03_GoalModel_UseCases/media/image1.png" style="width:6.9in;height:4.02745in" />

*Figure 1. ClubLedger goal model (KAOS notation)*

The top goal splits into five sub-goals. Four of them match the core features from the proposal, and the fifth (security) came from the risk table. Each sub-goal is refined into requirements, and each requirement is assigned to the agent responsible for it. "UPAC rules are kept up to date" is an **expectation**, since the system can't guarantee it on its own and depends on a person.

**2. Use Case Diagram**

<img src="../assets/03_GoalModel_UseCases/media/image2.png" style="width:6.4in;height:4.52402in" />

*Figure 2. ClubLedger use case diagram*

**3. Use Case Descriptions**

Each use case below matches the scenario with the same number in Assignment 04.

<table>
<colgroup>
<col style="width: 22%" />
<col style="width: 77%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Usecase Name</strong></th>
<th>Create Semester Budget</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><strong>Usecase No.</strong></td>
<td>UC-01</td>
</tr>
<tr class="even">
<td><strong>Description</strong></td>
<td>The treasurer sets up the organization's budget for the semester with line items and planned amounts.</td>
</tr>
<tr class="odd">
<td><strong>Precondition</strong></td>
<td><p>1. Treasurer is logged in with the treasurer role.</p>
<p>2. No budget exists yet for this semester.</p></td>
</tr>
<tr class="even">
<td><strong>Scenario</strong></td>
<td><p>1. Treasurer clicks "New Budget" and picks the semester.</p>
<p>2. System shows suggested categories (food, venue, travel).</p>
<p>3. Treasurer adds line items and a planned amount for each.</p>
<p>4. System checks the amounts and shows the total.</p>
<p>5. Treasurer saves the budget.</p></td>
</tr>
<tr class="odd">
<td><strong>Exception</strong></td>
<td><p>1. If an amount is negative or not a number, the system highlights it and blocks saving.</p>
<p>2. If a budget already exists for the semester, the system offers to open it instead.</p></td>
</tr>
<tr class="even">
<td><strong>PostCondition</strong></td>
<td><p>1. Budget is saved and visible to all officers.</p>
<p>2. Creation is recorded in the audit log.</p></td>
</tr>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 22%" />
<col style="width: 77%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Usecase Name</strong></th>
<th>Create &amp; Validate Funding Request</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><strong>Usecase No.</strong></td>
<td>UC-02</td>
</tr>
<tr class="even">
<td><strong>Description</strong></td>
<td>The treasurer builds a UPAC funding request and has the policy engine check it before exporting it.</td>
</tr>
<tr class="odd">
<td><strong>Precondition</strong></td>
<td><p>1. Treasurer is logged in and a budget exists.</p>
<p>2. Current UPAC rules (caps, deadlines, required documents) are loaded.</p></td>
</tr>
<tr class="even">
<td><strong>Scenario</strong></td>
<td><p>1. Treasurer starts a new request from the budget page.</p>
<p>2. Treasurer enters event details and amounts and uploads vendor quotes.</p>
<p>3. Treasurer clicks "Validate"; policy engine checks every line item (includes Check UPAC Rules).</p>
<p>4. If all checks pass, the system marks the request "Ready to Submit."</p>
<p>5. Treasurer exports the PDF packet (extends: only when ready).</p></td>
</tr>
<tr class="odd">
<td><strong>Exception</strong></td>
<td><p>1. If a line item is over its cap, the system flags it, names the rule, and keeps the request as a draft.</p>
<p>2. If a required document is missing, export stays disabled until it is uploaded.</p>
<p>3. If the event is inside the deadline window, the system warns the treasurer but still saves the draft.</p></td>
</tr>
<tr class="even">
<td><strong>PostCondition</strong></td>
<td><p>1. Request is saved as "Ready to Submit" with a PDF, or as "Draft" with failed rules listed.</p>
<p>2. Validation result is stored in the audit log.</p></td>
</tr>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 22%" />
<col style="width: 77%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Usecase Name</strong></th>
<th>Submit Reimbursement</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><strong>Usecase No.</strong></td>
<td>UC-03</td>
</tr>
<tr class="even">
<td><strong>Description</strong></td>
<td>A member who paid out of pocket asks to be paid back by uploading a receipt.</td>
</tr>
<tr class="odd">
<td><strong>Precondition</strong></td>
<td><p>1. Member is logged in and belongs to the organization.</p>
<p>2. The purchase fits a line item in the current budget.</p></td>
</tr>
<tr class="even">
<td><strong>Scenario</strong></td>
<td><p>1. Member clicks "Request Reimbursement."</p>
<p>2. Member enters the amount and picks a line item.</p>
<p>3. Member uploads a photo or PDF of the receipt (includes Upload Receipt).</p>
<p>4. System checks the receipt is attached and the line item is valid.</p>
<p>5. System emails the treasurer and shows the request as "Pending."</p></td>
</tr>
<tr class="odd">
<td><strong>Exception</strong></td>
<td><p>1. If the receipt is blurry or the wrong file type, the system asks for a clearer image or a PDF.</p>
<p>2. If the line item has no money left, the system accepts the request but flags it for the treasurer.</p></td>
</tr>
<tr class="even">
<td><strong>PostCondition</strong></td>
<td><p>1. Request is saved as "Pending" with the receipt attached.</p>
<p>2. Treasurer has been notified.</p></td>
</tr>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 22%" />
<col style="width: 77%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Usecase Name</strong></th>
<th>Review &amp; Approve Expense</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><strong>Usecase No.</strong></td>
<td>UC-04</td>
</tr>
<tr class="even">
<td><strong>Description</strong></td>
<td>The treasurer approves or rejects a pending request. Amounts over the adviser limit also need adviser sign-off.</td>
</tr>
<tr class="odd">
<td><strong>Precondition</strong></td>
<td><p>1. Treasurer is logged in.</p>
<p>2. At least one request is pending.</p></td>
</tr>
<tr class="even">
<td><strong>Scenario</strong></td>
<td><p>1. Treasurer opens a pending request.</p>
<p>2. System shows the amount, the receipt, and what is left in the line item.</p>
<p>3. Treasurer approves it.</p>
<p>4. If the amount is over the adviser limit, the system sends it to the adviser (extends: Adviser Sign-off).</p>
<p>5. System updates the line item balance and emails the member.</p></td>
</tr>
<tr class="odd">
<td><strong>Exception</strong></td>
<td><p>1. If the receipt is for something personal, the treasurer rejects it with a reason and the member is notified.</p>
<p>2. If the adviser has not responded after 5 days, the system sends a reminder.</p>
<p>3. An open request is locked so two officers can't approve it twice.</p></td>
</tr>
<tr class="even">
<td><strong>PostCondition</strong></td>
<td><p>1. Request is "Approved" or "Rejected."</p>
<p>2. Balance is updated if approved, and the decision is logged with who made it and when.</p></td>
</tr>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 22%" />
<col style="width: 77%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Usecase Name</strong></th>
<th>Year-End Handoff</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><strong>Usecase No.</strong></td>
<td>UC-05</td>
</tr>
<tr class="even">
<td><strong>Description</strong></td>
<td>The outgoing treasurer exports the year's records and hands the treasurer role to the next officer.</td>
</tr>
<tr class="odd">
<td><strong>Precondition</strong></td>
<td><p>1. Outgoing treasurer is logged in.</p>
<p>2. Incoming treasurer has an account in the organization.</p></td>
</tr>
<tr class="even">
<td><strong>Scenario</strong></td>
<td><p>1. Outgoing treasurer clicks "Year-End Handoff."</p>
<p>2. System checks for open items like pending reimbursements or missing receipts.</p>
<p>3. System generates the audit report as PDF and CSV (includes Generate Audit Report).</p>
<p>4. Outgoing treasurer assigns the role to the incoming treasurer.</p>
<p>5. Incoming treasurer accepts, and the old treasurer becomes read-only.</p></td>
</tr>
<tr class="odd">
<td><strong>Exception</strong></td>
<td><p>1. If open items remain, the system lists them and blocks the handoff.</p>
<p>2. If the incoming treasurer doesn't accept within 7 days, the old treasurer stays in charge and reminders are sent.</p></td>
</tr>
<tr class="even">
<td><strong>PostCondition</strong></td>
<td><p>1. Audit report is saved and downloadable.</p>
<p>2. Incoming treasurer has full access; the handoff is logged.</p></td>
</tr>
</tbody>
</table>

**4. Missing Requirements Found**

Building the goal tree showed gaps that my Assignment 04 scenarios skipped over:

> • **Who updates the UPAC rules?** The scenarios assumed rules were "loaded," but nothing said who keeps them current. I added this as an expectation on the treasurer, and the system will need a simple rule editor that links each rule to its handbook section.
>
> • **The adviser limit has to be set somewhere.** UC-04 depends on an "adviser limit," but every organization may have a different one. It needs to be a setting per organization.
>
> • **How long are records kept?** The handoff goal depends on old records being available for audits. I need to ask ASA how many years records must be kept.
