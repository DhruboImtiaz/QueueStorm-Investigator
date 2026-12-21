import test from "node:test";
import assert from "node:assert/strict";
import { metrics } from "../app/metrics.ts";
const now = new Date(2026, 2, 10, 12);
const stamp = now.getTime() / 1000;
const at = (date) => new Date(2026, 2, date).getTime() / 1000;
test("trend uses local days and counts multiple approval cycles on reopened cases", () => {
  const tickets = [
    {
      created_at: at(3),
      resolution_times: [at(4), at(9), stamp, stamp + 60],
      due_at: null,
    },
  ];
  const { buckets, sla } = metrics(tickets, now, 7);
  assert.deepEqual(
    buckets.map((b) => b.resolved),
    [1, 0, 0, 0, 0, 1, 1],
  );
  assert.equal(
    buckets.every((b) => !b.opened),
    true,
  );
  assert.deepEqual(sla, { later: 0, soon: 0, overdue: 0 });
  const long = metrics(tickets, now, 28).buckets;
  assert.equal(long[5].opened, 1);
  assert.equal(long[6].resolved, 2);
});
test("SLA includes only active deadlines and handles exact boundaries", () => {
  const tickets = [
    null,
    stamp,
    stamp - 1,
    stamp + 1,
    stamp + 3600,
    stamp + 3601,
  ].map((due_at) => ({ due_at, created_at: stamp, resolution_times: [] }));
  assert.deepEqual(metrics(tickets, now, 7).sla, {
    later: 1,
    soon: 2,
    overdue: 2,
  });
});
