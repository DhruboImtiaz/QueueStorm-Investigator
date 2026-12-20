# Ticket investigation and resolution

Phase 3 uses Alembic revision `006`. Try it in a disposable workspace with synthetic data. The hosted Phase 2 demo uses revision `005` until rollout.

## Follow one complaint

1. As an owner, [import the sample CSV](payments.md#import-a-synthetic-csv) for one test customer. In **Settings → Customer portal access**, choose that customer and enter the confirmed email of a test user. Verify their identity before granting access. QueueStorm sends no email.
2. Sign in as the customer in a second browser profile. Select **Open customer portal** from workspace setup or **Customer portal** in the sidebar. A customer does not need to join the support team or create a workspace.
3. Submit “My payment of BDT 250.50 failed” with reference `PAY-101`. Open the complaint to attach a synthetic receipt and check its status. The portal shows only submissions by that signed-in user under the active grant. A ticket created by staff for the same customer stays private.
4. In the staff view, refresh **Tickets**. Open the complaint and look for **TX-101**, the imported payment warning and the Payments Operations route. Expand **Show evidence** for the ranking signals and confidence calculation. The customer panel lists other visible tickets and internal notes. The timeline shows order IDs, references, settlement and refund details when available.
5. Assign the ticket. Choose **Request information**, write the question and submit it. In the portal, refresh the complaint and send a reply. Refresh the staff ticket to see the reply and the return to Investigating. For a staff-created ticket, contact the customer separately and use **Resume investigation**.
6. As the assignee, propose a resolution. An owner or manager enters a decision reason to approve or return the proposal. Only the approved resolution is shown to the portal customer. Try reopening it as the customer. The ticket returns to the unassigned queue with its history intact.
7. The owner can revoke portal access in Settings. Reissuing access creates a new grant and does not expose older submissions. Previously rendered content may remain visible until the next request or reload.

## Workflow and permissions

| Stage | Available actions |
| --- | --- |
| Open or reopened | Owner or manager assigns the case to a workspace member. |
| Investigating | Staff with ticket access request information or escalate. Only the assignee can submit a proposal. |
| Awaiting customer | The requester responds through the portal, or staff resume after an external follow-up. |
| Escalated | Staff resume work, or an owner or manager reassigns the ticket. Escalation flags the case in the queue without notifying another service. |
| Pending approval | Owner or manager approves or returns a proposal with a reason and its current revision. A stale decision fails with HTTP 409. |
| Resolved | The original portal requester, an owner or a manager can reopen with a reason. An owner or manager can close the ticket. |
| Closed | Final state. No reopening or additional uploads. |

Agents can work only on assigned tickets. Owners and managers can also act as assignees and approve their own proposals. Every approval requires a human decision. No action in this workflow moves funds, sends a message to a payment provider or freezes an account.

## Routing and deadlines

New staff, customer and simulated tickets run the existing [matching engine](architecture.md#matching-and-storage) during creation. The latest investigation supplies the department and priority. An older ticket without a result defaults to medium priority and customer support until someone runs an investigation. Search the queue by priority or department as well as ticket ID, complaint and customer name.

The default resolution targets are **critical 1 hour**, **high 4 hours**, **medium 24 hours** and **low 48 hours**. These are demo settings. The clock starts at creation or reopening, continues while waiting for a customer and stops on resolution. A new investigation can change priority without resetting the start time. The display updates every 30 seconds. Refresh to fetch another user's changes.

## Data boundaries

- Workspace routes use `/v1/organizations/{org}`. The owner manages `/portal` grants for existing customers. One confirmed email and one customer each have at most one grant per organization. `/v1/portal` lists available organizations. Requests under `/v1/portal/{access_id}/tickets` check the email, grant, organization, customer and requester identity.
- `qs_tickets` keeps the original assignment and resolution constraints. Optional stages distinguish waiting, escalation, reopening and closure. A revision check protects concurrent state changes. `qs_case_events` stores the actor, previous and next states, action, reason and timestamp. Earlier tickets retain their existing snapshots and notes without invented historical events.
- Portal responses omit internal notes, other tickets, analysis, payment details, staff attachments, proposals and decision reasons. Only information requests, customer replies, customer reopening messages and a finalized resolution are shared. Verify evidence independently before approving.
- `qs_case_files` stores base64 data privately in the database. Each active case accepts up to five customer files and five internal files, each up to 512 KiB. Supported formats are UTF-8 text, PNG, JPEG and PDF. The API checks sizes, names and signatures. Downloads require staff ticket access. Files are untrusted and have no malware scanning or automatic deletion. Use synthetic files only.
