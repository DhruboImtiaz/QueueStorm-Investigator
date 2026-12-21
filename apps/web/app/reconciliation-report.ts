export type Decision = {
  note: string;
  ticket_id: string | null;
  reviewed_by: string;
  reviewed_at: number;
};
export type Entry = {
  row_id: number;
  transaction_id?: string;
  order_id?: string;
  payment_reference?: string;
  customer_id?: string;
  gateway?: string;
  amount?: string;
  expected?: string;
  settled_amount?: string;
  order_status?: string;
  status?: string;
  settlement?: string;
  refund?: string;
  occurred_at?: string;
  method?: string;
  candidates?: string[];
  candidate_count?: number;
  supplied_order?: string;
  order_reference?: string;
  order_customer?: string;
  issues: string[];
  review?: Decision;
};
export type Report = {
  rows: Entry[];
  payments: number;
  orders: number;
  settlements: number;
  clean: number;
  checked: number;
  total: string;
  matched: string;
  unmatched: string;
  outstanding: string | null;
  excess: string;
  gateways: Record<string, { count: number; issues: number }>;
};
export const fields = {
  transaction_id: "Transaction",
  payment_reference: "Payment reference",
  order_id: "Order",
  customer_id: "Customer",
  amount: "Payment (BDT)",
  expected: "Order (BDT)",
  settled_amount: "Settlement (BDT)",
  gateway: "Gateway",
  status: "Payment status",
  order_status: "Order status",
  settlement: "Settlement status",
  refund: "Refund",
  occurred_at: "Timestamp",
  method: "Matched by",
  supplied_order: "Order on payment",
  order_reference: "Order reference",
  order_customer: "Order customer",
} as const;
export const keys = Object.keys(fields) as (keyof typeof fields)[];
function csvCell(value: string) {
  const safe = /^[\s\uFEFF]*[=+@-]/u.test(value) ? "'" + value : value;
  return '"' + safe.replaceAll('"', '""') + '"';
}
export function exportCsv(rows: Entry[]) {
  const header = [
    "Row",
    ...Object.values(fields),
    "Issues",
    "Candidates (first 10)",
    "Candidate count",
    "Decision",
    "Notes",
    "Reviewer",
    "Reviewed at",
    "Ticket",
  ];
  return [
    header,
    ...rows.map((r) => [
      String(r.row_id),
      ...keys.map((k) => r[k] || ""),
      r.issues.join(" | "),
      r.candidates?.join(" | ") || "",
      String(r.candidate_count || 0),
      r.review?.ticket_id
        ? "Ticket created"
        : r.review
          ? "Reviewed"
          : r.issues.length
            ? "Needs review"
            : "Matched",
      r.review?.note || "",
      r.review?.reviewed_by || "",
      r.review ? new Date(r.review.reviewed_at * 1000).toISOString() : "",
      r.review?.ticket_id || "",
    ]),
  ]
    .map((line) => line.map(csvCell).join(","))
    .join("\r\n");
}
