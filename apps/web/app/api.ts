import { createClient } from "@supabase/supabase-js";
const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
export const supabase = url && key ? createClient(url, key) : null;
export type Role = "owner" | "manager" | "agent";
export type Org = { org_id: string; name: string; role: Role };
export type Profile = {
  user_id: string;
  email: string;
  name: string;
  organizations: Org[];
};
export type Team = {
  members: { user_id: string; display_name: string; role: Role }[];
  invitations: {
    invite_id: string;
    role: Role;
    email: string;
    expires_at: number;
  }[];
};
export type Ticket = {
  ticket_id: string;
  complaint: string;
  assignee: string | null;
  status: keyof typeof states;
  priority: string;
  department: string;
  revision: number;
  due_at: number | null;
  from_portal: boolean;
  customer_id: string;
  customer: string;
  created_at: number;
  resolution: string | null;
};
export type QueueTicket = Ticket & { resolution_times: number[] };
export type Detail = Ticket & {
  linked: boolean;
  previous: Ticket[];
  events: {
    actor: string;
    display_name: string | null;
    action: string;
    previous_state: keyof typeof states | null;
    next_state: keyof typeof states;
    reason: string;
    created_at: number;
    revision: number;
  }[];
  payments: {
    transaction_id: string;
    order_id: string | null;
    gateway: string | null;
    payment_reference: string | null;
    amount: string;
    currency: string | null;
    counterparty: string;
    status: string;
    source: string;
    occurred_at: string;
    settlement_status: string | null;
    refund_status: string | null;
  }[];
  files: { slot: number; file_name: string; audience: string }[];
  comments: { body: string; display_name: string; created_at: number }[];
  latest: null | {
    confidence: number;
    confidence_points: Record<string, number>;
    candidates: {
      transaction_id: string;
      score: number;
      points: Record<string, number>;
    }[];
    case_type: string;
    agent_summary: string;
    evidence_verdict: string;
    recommended_next_action: string;
    human_review_required: boolean;
    reason_codes: string[];
    relevant_transaction_id: string | null;
  };
};
export type Customer = {
  customer_id: string;
  name: string;
  can_import: boolean;
};
export const roles = {
  owner: "Owner",
  manager: "Manager",
  agent: "Support agent",
};
export const states = {
  open: "Open",
  assigned: "Investigating",
  awaiting_customer: "Awaiting customer",
  escalated: "Escalated",
  review: "Pending approval",
  resolved: "Resolved",
  reopened: "Reopened",
  closed: "Closed",
};
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const session = (await supabase?.auth.getSession())?.data.session;
  if (!session) throw new ApiError(401, "Sign in to continue.");
  const response = await fetch("/api/v1" + path, {
    method,
    cache: "no-store",
    headers: {
      Authorization: "Bearer " + session.access_token,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const result = await response.json().catch(() => null);
  // A waking host or a proxy timeout can return HTML, even with a 200 status.
  if (result === null)
    throw new ApiError(
      response.ok ? 502 : response.status,
      method === "GET"
        ? "The API may still be starting. Wait a minute and try again."
        : "The API did not confirm this change. Refresh and check before retrying.",
    );
  if (!response.ok)
    throw new ApiError(
      response.status,
      result?.detail ||
        result?.details?.[0]?.message ||
        "Could not reach the QueueStorm API. Try again.",
    );
  return result;
}
