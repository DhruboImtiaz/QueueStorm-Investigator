import type { Ticket } from "./api";

export const blank = { query: "", status: "", priority: "" };
export type Filter = typeof blank;
export type View = Filter & { name: string };

export function matches(t: Ticket, filter: Filter) {
  const q = filter.query.trim().toLowerCase();
  return (
    (!filter.status || t.status === filter.status) &&
    (!filter.priority || t.priority === filter.priority) &&
    (!q ||
      [
        t.ticket_id,
        t.customer,
        t.complaint,
        t.priority,
        t.department.replaceAll("_", " "),
      ].some((value) => value.toLowerCase().includes(q)))
  );
}

export function readViews(raw: string | null, states: string[]): View[] {
  if (!raw) return [];
  try {
    const items = JSON.parse(raw);
    if (!Array.isArray(items)) return [];
    return items.filter(
      (v) =>
        v &&
        typeof v.name === "string" &&
        v.name.trim() &&
        v.name.length <= 40 &&
        typeof v.query === "string" &&
        v.query.length <= 200 &&
        (v.status === "" || states.includes(v.status)) &&
        ["", "critical", "high", "medium", "low"].includes(v.priority),
    );
  } catch {
    return [];
  }
}
