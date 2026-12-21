import test from "node:test";
import assert from "node:assert/strict";
import { blank, matches, readViews } from "../app/filters.ts";

test("saved views combine status, priority and search", () => {
  const ticket = {
    ticket_id: "QS-123",
    customer: "Demo",
    complaint: "Refund",
    priority: "high",
    status: "open",
    department: "payments_ops",
  };
  const view = {
    name: "Ops",
    status: "open",
    priority: "high",
    query: " Payments OPS ",
  };
  const [saved] = readViews(JSON.stringify([view]), ["open"]);
  assert.equal(matches(ticket, saved), true);
  for (const field of ["status", "priority", "query"])
    assert.equal(matches(ticket, { ...saved, [field]: "other" }), false);
  assert.equal(matches(ticket, blank), true);
});
test("stale or malformed browser data cannot break the queue", () => {
  for (const raw of [
    null,
    "{",
    "{}",
    '[null,{},{"name":"old","query":"","priority":"","status":"removed"}]',
  ])
    assert.deepEqual(readViews(raw, ["open"]), []);
});
