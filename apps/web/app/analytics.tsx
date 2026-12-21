import { useEffect, useState } from "react";
import type { QueueTicket } from "./api";
import { metrics } from "./metrics";

export default function Analytics({ tickets }: { tickets: QueueTicket[] }) {
  const [now, setNow] = useState(() => new Date());
  const [days, setDays] = useState<7 | 28>(7);
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 30000);
    return () => clearInterval(timer);
  }, []);
  const { buckets, sla } = metrics(tickets, now, days);
  const max = Math.max(1, ...buckets.flatMap((b) => [b.opened, b.resolved]));
  const total = sla.later + sla.soon + sla.overdue;
  const states = [
    ["later", "More than 1h left", sla.later],
    ["soon", "Due within 1h", sla.soon],
    ["overdue", "Overdue", sla.overdue],
  ] as const;
  return (
    <section className="card analytics" aria-label="Queue analytics">
      <div>
        <div className="row">
          <h3>Resolution trend</h3>
          <select
            aria-label="Trend period"
            value={days}
            onChange={(e) => setDays(e.target.value === "7" ? 7 : 28)}
          >
            <option value={7}>7 days</option>
            <option value={28}>28 days</option>
          </select>
        </div>
        <div className="legend">
          <span>
            <i className="opened" />
            Opened <b>{buckets.reduce((n, b) => n + b.opened, 0)}</b>
          </span>
          <span>
            <i className="resolved" />
            Approved <b>{buckets.reduce((n, b) => n + b.resolved, 0)}</b>
          </span>
        </div>
        <div className="trend">
          {buckets.map(({ start, end, opened, resolved }) => {
            const last = new Date(end.getTime() - 1);
            const range =
              start.toLocaleDateString() +
              (days === 7 ? "" : " – " + last.toLocaleDateString());
            const label =
              range + " · " + opened + " opened · " + resolved + " approved";
            return (
              <div
                key={start.getTime()}
                role="img"
                aria-label={label}
                title={label}
              >
                <div className="bars">
                  <div
                    className="opened"
                    style={{ height: (opened / max) * 100 + "%" }}
                  >
                    <span>{opened || ""}</span>
                  </div>
                  <div
                    className="resolved"
                    style={{ height: (resolved / max) * 100 + "%" }}
                  >
                    <span>{resolved || ""}</span>
                  </div>
                </div>
                <small>
                  {days === 7
                    ? start.toLocaleDateString("en", { weekday: "short" })
                    : start.toLocaleDateString("en-GB", {
                        day: "numeric",
                        month: "short",
                      })}
                </small>
              </div>
            );
          })}
        </div>
        <small>
          {days === 7 ? "Daily" : "4-day totals by start date"} · Each approved
          resolution counts once.
        </small>
      </div>
      <div>
        <h3>SLA health</h3>
        <p>
          {total ? (
            <>
              <strong>
                {Math.round((100 * (total - sla.overdue)) / total)}%
              </strong>{" "}
              within deadline
            </>
          ) : (
            "No active deadlines"
          )}
        </p>
        <div className="sla-track" aria-hidden>
          {states.map(([key, , n]) => (
            <div
              key={key}
              className={key}
              style={{ width: total ? (n / total) * 100 + "%" : 0 }}
            />
          ))}
        </div>
        {states.map(([key, label, n]) => (
          <div key={key} className="sla-item">
            <i className={key} />
            {label}
            <b>{n}</b>
          </div>
        ))}
      </div>
    </section>
  );
}
