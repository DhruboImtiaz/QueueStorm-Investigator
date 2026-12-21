# Organization workspaces

## Access and invitations

An organization is a business workspace. A verified Supabase user can belong to multiple organizations, with one role per membership. The workspace switcher changes the active organization. A profile name is shared across the user's workspaces.

| Action | Owner | Manager | Support agent |
| --- | --- | --- | --- |
| Change organization name, invite or remove teammates, change roles | Yes | No | No |
| Grant or revoke customer portal access | Yes | No | No |
| View members | Yes | Yes | Yes |
| Create or assign tickets, see the full queue, approve resolutions | Yes | Yes | No |
| Browse payments, import CSVs, view import history or run simulations | Yes | Yes | No |
| [Compare exports, review discrepancies and download reports](reconciliation.md) | Yes | Yes | No |
| Investigate or comment on tickets | All | All | Assigned only |
| Submit a resolution | As assignee | As assignee | As assignee |

1. Sign in and create an organization. Its creator becomes the owner.
2. In Team, create an invitation for a manager or support agent. Copy the link before closing the dialog and share it privately. QueueStorm does not send invitation emails.
3. The recipient opens the link and signs in with the invited, confirmed email. If confirmation opens a different tab, reopen the invitation in the signed-in browser.
4. The recipient accepts the invitation. The token expires after seven days and can be used once. Revoke an unused invitation in Team before issuing a replacement.

Only a digest of the invitation token is stored in the database. The link carries the token in a fragment. The browser moves it into session storage until acceptance or dismissal. A localhost link only works on the machine serving that workspace. Use two browser profiles on the same machine for local testing.

An accepted invitation cannot be used to rejoin after removal. The API creates the membership and marks the invitation used in one transaction. To restore access, the owner must issue a new invitation.

## Workspace controls

- **Appearance** is the half-filled circle in the header. Select System, Light or Dark and a font size. XS, S, M, L and XL use base sizes of 12, 13, 14, 15 and 16 pixels. L preserves the original size. These settings also apply to sign-in and the customer portal.
- **Quick search** opens with the search button, Cmd+K or Ctrl+K. Search by page, action, ticket ID or customer name. Use the arrow keys and Enter to open a result or Escape to dismiss the palette.
- **Tickets** lets you combine text, status and priority. Choose **Save filter** and name the combination. Select its name to apply it or the adjacent × to delete it. Clearing filters leaves saved combinations intact.
- **Ticket density** applies to both recent tickets and the full queue. Compact hides the complaint preview and reduces row padding. Comfortable restores the preview.

The browser remembers appearance, density and the desktop sidebar position on this device. A saved filter includes its name and search text in browser storage, keyed by user and workspace. Signing out leaves it on the device. Avoid saving sensitive search terms on shared devices.

### Reading the dashboard

Overview covers the latest 100 tickets visible to you, including only your assignments if you are a support agent. The same limit applies to ticket search and saved filters. Refresh the workspace for new activity.

**Resolution trend** compares openings with recorded approvals. The 7-day view uses local calendar days. The 28-day view groups four days per bar pair, labeled by the first day. Reopening keeps past approvals in the chart. A second approval counts as a separate event. Older resolutions without a recorded approval event do not contribute to the approval count.

**SLA health** shows the percentage of active deadlines that have not expired. The breakdown separates overdue tickets, those due within the next hour and those with more time left. Resolved and closed tickets have no active deadline. Reopening starts a fresh deadline.

## Ticket workflow

Create a ticket for a new or existing customer. An investigation runs at creation. Assign the ticket and add internal notes. The [case guide](cases.md) covers the portal, escalation, attachments, approval history and reopening. The assignee submits a resolution. An owner or manager reviews it and can approve it or send it back for changes. Returning a ticket clears the proposed resolution. Approving a ticket records a status change only. It never triggers a payment or a refund.

Manual customer creation does not attach a financial account. An administrator must verify the customer's identity and link an account in the database to make verified account transactions available. The investigation endpoint uses stored records only. A customer without a linked account can have [CSV or simulated payments](payments.md). Owners and managers can import payments for one customer at a time, view history and simulate tickets. Agents can investigate assigned tickets. Original account tables remain separate. Existing Phase 0 accounts do not automatically become members of a workspace.

## Isolation and deployment

The API checks the verified identity, organization membership and action-specific role on each request. The browser rechecks membership when the window regains focus and every 30 seconds while visible. Previously displayed data can remain on screen until the next check. An access denial clears the local workspace view and triggers another membership check.

Workspace endpoints use the `/v1` prefix. Next.js forwards `/api/v1` to FastAPI. Set `QUEUE_API_URL` to the public HTTPS API origin before building for a hosted environment. Use a Supabase project with the corresponding confirmation redirect URLs configured.

For PostgreSQL, a migration administrator applies migrations through revision `007` for Phase 4. Use the restricted `qs_runtime` connection and `ENV=production` to run the API. The migration creates workspace tables and a private schema for membership checks. It adds a policy to read verified customer transactions in the current organization. It leaves existing account history intact. Take a backup before rollout. Downgrade refuses to discard populated user profiles.

Run `python -m pytest -q` for API checks with isolated identities, then `python tests/docker_check.py` for disposable PostgreSQL policy tests and the persistence check. Run `npm test`, `npm run typecheck` and `npm run build` from `apps/web`. SQLite exercises application permissions only. PostgreSQL also enforces row policies.

## Two-user preview check

Use synthetic data and two confirmed test users in separate browser profiles on the same machine. Start the preview with `.venv/bin/python scripts/dev.py`. The local database starts empty even if the users already have production payment records.

1. Open [QueueStorm](http://127.0.0.1:3011) in each profile. As user A create Red Shop. As user B create Blue Shop. Create a ticket in each. Verify each user sees only their own workspace and ticket.
2. As A open Team and create a support agent invitation for B. Copy the link into B's browser. Accept and switch between organizations. B should remain the owner of Blue Shop and see an empty queue as a support agent at Red Shop.
3. As A assign the Red Shop ticket to B. As B refresh Red Shop, open that ticket, run an investigation and add a note. Expect no transaction match for a new customer. Submit a proposed resolution. B should have no approval control.
4. As A refresh, check the proposal and approve it. Temporarily change B to manager. B should see the full Red queue. Restore the agent role and verify that only assigned tickets remain on the next membership check.
5. Remove B from Red Shop. Refresh in both profiles. B should retain only Blue Shop. A should still see the note attributed to a former member. Reopening the used invitation should fail to restore access.
6. Check the sign-in form and ticket dialog at a phone width as well as a desktop width. Confirm that forms, queue filters and sign-out controls are reachable.

## Current limits

The overview counts the 100 most recent accessible tickets. The incident tables reserve the data model for a later workflow. Incident management and automated invitation delivery remain future work. The starter layout uses CSS and Lucide icons. No live Supabase schema changes are made by the local launcher.
