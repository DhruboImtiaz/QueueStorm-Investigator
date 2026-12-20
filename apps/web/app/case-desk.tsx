import { useState, useEffect, type FormEvent } from "react";
import { Activity, RefreshCw, Paperclip } from "lucide-react";
import { api, states, type Detail, type Team } from "./api";
import { download, Upload, type Action } from "./evidence";

export function Deadline({ due }: { due: number | null }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!due) return;
    const timer = setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(timer);
  }, [due]);
  if (!due) return <>SLA ended</>;
  const mins = Math.ceil(Math.abs(due * 1000 - now) / 60000);
  const late = due * 1000 <= now;
  return (
    <b className={late ? "late" : "clock"}>
      {Math.floor(mins / 60)}h {mins % 60}m {late ? "overdue" : "left"}
    </b>
  );
}

const label = (s: string) => s.replaceAll("_", " ");
const when = (ts: number) => new Date(ts * 1000).toLocaleString();
const breakdown = (points: Record<string, number>) =>
  Object.entries(points)
    .map(([k, v]) => label(k) + " " + (v > 0 ? "+" : "") + v)
    .join(" · ") || "No matching signals";

type Props = {
  t: Detail;
  team: Team;
  userId: string;
  manage: boolean;
  member: (id: string | null) => string;
  root: string;
  action: Action;
  busy: boolean;
  refresh: () => Promise<void>;
  open: (id: string) => Promise<void>;
};

export default function CaseDesk({
  t,
  team,
  userId,
  manage,
  member,
  root,
  action,
  busy,
  refresh,
  open,
}: Props) {
  const result = t.latest;
  const [choice, choose] = useState("");
  const done = ["resolved", "closed"].includes(t.status);
  const active = !done && t.status !== "review";
  const intake = t.events.find((e) => e.action === "created");
  const paths: Record<string, string> = {
    request: "Request information",
    resume: "Resume investigation",
    escalate: "Escalate",
    return: "Return for changes",
    reopen: "Reopen",
    close: "Close permanently",
    approve: "Approve resolution",
    submit: "Submit for approval",
  };
  const options =
    t.status === "assigned"
      ? [...(t.assignee === userId ? ["submit"] : []), "request", "escalate"]
      : ["escalated", "awaiting_customer"].includes(t.status)
        ? ["resume"]
        : t.status === "review" && manage
          ? ["approve", "return"]
          : t.status === "resolved" && manage
            ? ["reopen", "close"]
            : [];
  const next = options.includes(choice) ? choice : options[0];
  function post(path: string, body: unknown, form?: HTMLFormElement) {
    void action(async () => {
      await api(root + "/" + path, "POST", body);
      form?.reset();
      choose("");
      await refresh();
    });
  }
  function resolve(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const text = new FormData(e.currentTarget).get("text");
    const revision = t.revision;
    if (next === "submit") post("submit", { text }, e.currentTarget);
    else if (next === "approve")
      post("approve", { text, revision }, e.currentTarget);
    else post("transition", { action: next, text, revision }, e.currentTarget);
  }
  const matched = result?.relevant_transaction_id;
  return (
    <>
      <div className="case-strip">
        <span className="badge" data-status={t.status}>
          <i />
          {states[t.status]}
        </span>
        <strong data-priority={t.priority}>{t.priority} priority</strong>
        <span>{label(t.department)}</span>
        <span>
          SLA · <Deadline due={t.due_at} />
        </span>
        <button
          disabled={busy}
          aria-label="Refresh ticket"
          onClick={() => action(refresh)}
        >
          <RefreshCw size={15} />
        </button>
      </div>
      <div className="case-columns">
        <section>
          <h3>{t.customer}</h3>
          <small>
            {t.linked ? "Linked payment account" : "Workspace customer"} ·{" "}
            {t.customer_id.slice(0, 8)}
          </small>
          {t.from_portal && <p>Submitted by {intake?.reason}</p>}
          <h4>Risk indicators</h4>
          <p>
            {!result
              ? "No investigation recorded yet."
              : result.human_review_required
                ? "Human review required"
                : "Standard approval process"}
          </p>
          {result?.reason_codes.includes("unverified_csv_history") && (
            <div className="alert">
              Unverified CSV evidence. Check the provider record before
              resolving.
            </div>
          )}
          {result?.reason_codes.includes("simulated_history") && (
            <div className="csv-note">Simulated history</div>
          )}
          <h4>Previous tickets · {t.previous.length}</h4>
          {!t.previous.length && <small>No other visible tickets.</small>}
          {t.previous.map((p) => (
            <button
              disabled={busy}
              className="link"
              key={p.ticket_id}
              onClick={() => action(() => open(p.ticket_id))}
            >
              {p.ticket_id} · {states[p.status]}
            </button>
          ))}
          <h4>Internal notes</h4>
          {t.comments.map((c, i) => (
            <div className="record" key={i}>
              <small>
                {c.display_name} · {when(c.created_at)}
              </small>
              <p>{c.body}</p>
            </div>
          ))}
          {t.status !== "closed" && (
            <form
              className="case-form"
              onSubmit={(e) => {
                e.preventDefault();
                post(
                  "comments",
                  { text: new FormData(e.currentTarget).get("text") },
                  e.currentTarget,
                );
              }}
            >
              <textarea
                name="text"
                aria-label="Internal note"
                required
                placeholder="Only your team can see this"
                maxLength={3000}
              />
              <button disabled={busy}>Add note</button>
            </form>
          )}
        </section>
        <section>
          <h3>Complaint</h3>
          <small>{when(t.created_at)}</small>
          <p>{t.complaint}</p>
          <h4>Payment timeline · {t.payments.length}</h4>
          {!t.payments.length && <p>No payment history for this customer.</p>}
          <div className="case-scroll">
            {t.payments.map((p) => (
              <details
                key={p.transaction_id}
                className={matched === p.transaction_id ? "payment-match" : ""}
                open={matched === p.transaction_id}
              >
                <summary>
                  {matched === p.transaction_id ? "Matched · " : ""}
                  {p.transaction_id} · {p.currency} {p.amount} · {p.status}
                  <small>
                    {p.counterparty} ·{" "}
                    {new Date(p.occurred_at).toLocaleString()}
                  </small>
                </summary>
                <p>
                  {p.gateway} · {p.payment_reference || "No reference"}
                  <br />
                  Order {p.order_id || "unavailable"} · {p.source}
                </p>
                {p.settlement_status && (
                  <small>Settlement · {label(p.settlement_status)}</small>
                )}
                {p.refund_status && <small>Refund · {p.refund_status}</small>}
              </details>
            ))}
          </div>
          <h4>Supporting evidence</h4>
          {t.files.map((f) => (
            <button
              className="link"
              disabled={busy}
              key={f.slot}
              onClick={() => action(() => download(root, f.slot))}
            >
              <Paperclip size={15} />
              {f.file_name} · {f.audience}
            </button>
          ))}
          {active && (
            <Upload root={root} busy={busy} action={action} refresh={refresh} />
          )}
          <h4>Resolution history</h4>
          {t.events.length === 0 && <small>No recorded changes yet.</small>}
          {t.events.map((e) => (
            <div className="record" key={e.revision}>
              <b>
                {label(e.action)} ·{" "}
                {e.previous_state && states[e.previous_state] + " → "}
                {states[e.next_state]}
              </b>
              <small>
                {e.display_name || e.actor} · {when(e.created_at)}
              </small>
              <p>
                {e.action === "assigned"
                  ? team.members.find((m) => m.user_id === e.reason)
                      ?.display_name || e.reason
                  : e.reason}
              </p>
            </div>
          ))}
        </section>
        <section>
          <h3>Investigation</h3>
          {result && (
            <div className="case-result">
              <strong>
                {label(result.case_type)} · {label(result.evidence_verdict)}
              </strong>
              <p>{result.agent_summary}</p>
              <details>
                <summary>
                  {Math.round(result.confidence * 100)}% confidence · Show
                  evidence
                </summary>
                <small>
                  Rule score, capped at 100. This is not a probability.
                </small>
                <p>{breakdown(result.confidence_points)}</p>
                <small>{result.reason_codes.map(label).join(" · ")}</small>
                {result.candidates.map((c) => (
                  <div className="record" key={c.transaction_id}>
                    {c.transaction_id} · {c.score} ranking points
                    <small>{breakdown(c.points)}</small>
                  </div>
                ))}
              </details>
              <h4>Recommended action</h4>
              <p>{result.recommended_next_action}</p>
            </div>
          )}
          {active && (
            <button
              disabled={busy}
              onClick={() => post("investigate", undefined)}
            >
              <Activity size={15} />
              Run investigation
            </button>
          )}
          <h4>Assignment</h4>
          {manage && active && t.status !== "awaiting_customer" ? (
            <form
              className="case-form"
              onSubmit={(e) => {
                e.preventDefault();
                post("assign", {
                  user_id: new FormData(e.currentTarget).get("user_id"),
                });
              }}
            >
              <select
                key={t.assignee}
                aria-label="Assign to"
                name="user_id"
                defaultValue={t.assignee || ""}
                required
              >
                <option value="" disabled>
                  Choose teammate
                </option>
                {team.members.map((m) => (
                  <option key={m.user_id} value={m.user_id}>
                    {m.display_name}
                  </option>
                ))}
              </select>
              <button disabled={busy}>Assign</button>
            </form>
          ) : (
            <p>{member(t.assignee)}</p>
          )}
          {t.resolution && (
            <>
              <h4>{done ? "Approved resolution" : "Proposed resolution"}</h4>
              <p>{t.resolution}</p>
            </>
          )}
          {options.length > 0 && (
            <form className="case-form" key={t.revision} onSubmit={resolve}>
              <label>
                Next step
                <select value={next} onChange={(e) => choose(e.target.value)}>
                  {options.map((k) => (
                    <option value={k} key={k}>
                      {paths[k]}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {next === "submit"
                  ? "Proposed resolution"
                  : next === "request"
                    ? "Information needed"
                    : "Decision reason"}
                <textarea
                  key={next}
                  required
                  name="text"
                  rows={3}
                  maxLength={3000}
                />
              </label>
              <small>
                {next === "close"
                  ? "Closing prevents reopening."
                  : next === "request"
                    ? t.from_portal
                      ? "Visible in the customer portal."
                      : "Contact the customer separately, then resume here."
                    : next === "submit"
                      ? "Portal customers see this only after approval."
                      : next === "approve"
                        ? "Records your decision and publishes the resolution to the requester. No funds move."
                        : "Internal record only."}
              </small>
              <button disabled={busy} className="primary">
                {paths[next]}
              </button>
            </form>
          )}
        </section>
      </div>
    </>
  );
}
