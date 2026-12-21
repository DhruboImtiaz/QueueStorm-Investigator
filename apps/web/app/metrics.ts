import type { QueueTicket } from "./api";

// Use local calendar boundaries, including the current day, even across DST.
export function metrics(tickets: QueueTicket[], now: Date, days: 7 | 28) {
  const span = days / 7;
  const buckets = Array.from({ length: 7 }, (_, i) => {
    const start = new Date(
      now.getFullYear(),
      now.getMonth(),
      now.getDate() + 1 - days + i * span,
    );
    const end = new Date(start);
    end.setDate(start.getDate() + span);
    return { start, end, opened: 0, resolved: 0 };
  });
  const seconds = now.getTime() / 1000;
  function record(time: number, key: "opened" | "resolved") {
    if (time > seconds) return;
    const bucket = buckets.find(
      (b) => time * 1000 >= b.start.getTime() && time * 1000 < b.end.getTime(),
    );
    if (bucket) bucket[key]++;
  }
  const sla = { later: 0, soon: 0, overdue: 0 };
  for (const t of tickets) {
    record(t.created_at, "opened");
    for (const at of t.resolution_times) record(at, "resolved");
    if (t.due_at === null) continue;
    if (t.due_at <= seconds) sla.overdue++;
    else if (t.due_at <= seconds + 3600) sla.soon++;
    else sla.later++;
  }
  return { buckets, sla };
}
