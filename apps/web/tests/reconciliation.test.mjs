import { test } from "node:test";
import assert from "node:assert/strict";
import { exportCsv } from "../app/reconciliation-report.ts";
test("reconciliation export retains exact amounts and escapes spreadsheet formulas and quotes", () => {
  const csv = exportCsv([
    {
      row_id: 2,
      amount: "29.90",
      gateway: "=1+1",
      issues: ["Partial payment"],
      review: {
        ticket_id: "QS-5",
        reviewed_by: "abc",
        reviewed_at: 1,
        note: '  +SUM(1,2) "test"',
      },
    },
  ]);
  assert.ok(csv.includes('"29.90"'));
  assert.ok(csv.includes("'=1+1"));
  assert.ok(csv.includes('\'  +SUM(1,2) ""test""'));
  assert.ok(csv.includes('"Ticket created"'));
  assert.ok(csv.endsWith('"QS-5"'));
});
