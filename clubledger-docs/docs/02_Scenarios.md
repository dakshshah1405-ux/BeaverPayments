**CMPSC 320: SOFTWARE ENGINEERING**

**Assignment 04: ClubLedger Scenarios**

Daksh (dms8380) \| Dr. Irish Singh

ClubLedger helps student organizations manage budgets, UPAC funding requests, and reimbursements. Below are scenarios for its main features.

*Key: green text = actor, <span class="mark">yellow highlight = goal</span>.*

**1. Creating a Semester Budget**

**Description:** The treasurer sets up the budget for the semester.

**Actors:** Treasurer, ClubLedger system

**Pre-conditions:** The treasurer is logged in and no budget exists for this semester yet.

**Main Flow**

> 1\. The treasurer clicks "New Budget" and picks the semester.
>
> 2\. The system shows an empty budget with suggested categories like food, venue, and travel.
>
> 3\. The treasurer <span class="mark">adds line items and a planned amount for each</span>.
>
> 4\. The system <span class="mark">checks the amounts and shows the total</span>.
>
> 5\. The treasurer saves, and <span class="mark">the budget shows up on the dashboard</span>.

**What Can Go Wrong**

> **Bad amount:** The treasurer types a negative number or text. The system <span class="mark">highlights the field and won't save</span> until it's fixed.
>
> **Budget already exists:** The system <span class="mark">warns that this semester already has a budget</span> and offers to open it instead.

**Concurrent Activities:** The system autosaves a draft while the treasurer works. Other officers can view but not edit until it's saved.

**Post-conditions:** A budget with line items is saved and logged in the audit log.

**2. Checking a UPAC Funding Request**

**Description:** The treasurer writes a funding request and has ClubLedger check it against UPAC rules before submitting.

**Actors:** Treasurer, ClubLedger system, Policy engine

**Pre-conditions:** A budget exists and the UPAC rules (caps, deadlines, required documents) are loaded.

**Main Flow**

> 1\. The treasurer starts a new funding request from the budget page.
>
> 2\. The treasurer enters the event details and amounts and uploads vendor quotes.
>
> 3\. The treasurer clicks "Validate" and the policy engine <span class="mark">checks each line item against the rules</span>.
>
> 4\. If everything passes, the system <span class="mark">marks the request "Ready to Submit"</span>.
>
> 5\. The treasurer <span class="mark">exports a PDF packet</span> to send to UPAC.

**What Can Go Wrong**

> **Over the cap:** The performer fee is above the UPAC limit. The system <span class="mark">flags it in red and names the rule</span>, and the request stays a draft.
>
> **Missing document:** A quote wasn't uploaded. The system <span class="mark">lists what's missing</span> and keeps export disabled.

**Concurrent Activities:** Other officers can keep logging expenses while the check runs. File uploads happen in the background.

**Post-conditions:** The request is saved as either "Ready to Submit" with a PDF or "Draft" with the failed rules listed.

**3. Submitting a Reimbursement**

**Description:** A member who paid out of pocket asks to get paid back.

**Actors:** Club member, ClubLedger system, Treasurer

**Pre-conditions:** The member belongs to the organization and the purchase fits a budget line item.

**Main Flow**

> 1\. The member clicks "Request Reimbursement."
>
> 2\. The member <span class="mark">enters the amount, picks a line item, and uploads the receipt</span>.
>
> 3\. The system <span class="mark">checks that the receipt is attached and the line item is valid</span>.
>
> 4\. The system <span class="mark">emails the treasurer</span> and shows the request as "Pending."

**What Can Go Wrong**

> **Unreadable receipt:** The photo is blurry or the wrong file type. The system <span class="mark">asks for a clearer image or a PDF</span>.
>
> **Line item is out of money:** The system <span class="mark">accepts it but flags it</span> so the treasurer can decide what to do.

**Concurrent Activities:** Multiple members can submit at once. The budget balance only changes after approval.

**Post-conditions:** The request is saved as "Pending" with the receipt, and the treasurer has been notified.

**4. Approving an Expense**

**Description:** The treasurer reviews a pending request and approves or rejects it. Bigger amounts also need the adviser.

**Actors:** Treasurer, Faculty adviser, ClubLedger system

**Pre-conditions:** At least one request is pending.

**Main Flow**

> 1\. The treasurer opens a pending request.
>
> 2\. The system shows the amount, the receipt, and what's left in the line item.
>
> 3\. The treasurer <span class="mark">approves it</span>. If it's over the adviser limit, the system <span class="mark">sends it to the adviser</span>.
>
> 4\. The faculty adviser <span class="mark">signs off</span>.
>
> 5\. The system <span class="mark">updates the balance and tells the member</span>.

**What Can Go Wrong**

> **Rejected:** The receipt is for something personal. The treasurer <span class="mark">rejects it with a reason</span> and the member is notified.
>
> **Adviser doesn't respond:** After five days, the system <span class="mark">sends a reminder</span> to the adviser and the treasurer.

**Concurrent Activities:** New requests can come in during review. An open request is locked so two officers can't approve it twice.

**Post-conditions:** The request is "Approved" or "Rejected," the balance is updated if approved, and the decision is logged.

**5. Year-End Handoff**

**Description:** The outgoing treasurer exports the records and hands access to the next treasurer.

**Actors:** Outgoing treasurer, Incoming treasurer, ClubLedger system

**Pre-conditions:** The incoming treasurer has an account in the organization.

**Main Flow**

> 1\. The outgoing treasurer clicks "Year-End Handoff."
>
> 2\. The system <span class="mark">checks for open items</span> like pending reimbursements or missing receipts.
>
> 3\. The system <span class="mark">creates an audit report</span> as a PDF and CSV.
>
> 4\. The outgoing treasurer <span class="mark">gives the treasurer role to the incoming treasurer</span>.
>
> 5\. The incoming treasurer accepts, and the old treasurer becomes read-only.

**What Can Go Wrong**

> **Open items left:** The system <span class="mark">lists them and blocks the handoff</span> until they're resolved.
>
> **New treasurer doesn't accept:** The system <span class="mark">keeps the old treasurer in charge and sends reminders</span>.

**Concurrent Activities:** The report builds in the background and a download link is emailed when ready. New requests pause until the handoff finishes.

**Post-conditions:** The audit report is saved, the new treasurer has full access, and the handoff is logged.
