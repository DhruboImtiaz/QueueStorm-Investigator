"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  ChevronRight,
  Download,
  FileSpreadsheet,
  FlaskConical,
  Plus,
  Scale,
  Search,
} from "lucide-react";
import { api, ApiError, type Customer } from "./api";
import Dialog from "./dialog";
import Skeleton from "./skeleton";
import { readCsvFile } from "./csv-file";
import {
  exportCsv,
  fields,
  keys,
  type Entry,
  type Report,
  type Decision,
} from "./reconciliation-report";

type Props = {
  root: string;
  compact: boolean;
  uid: string;
  customers: Customer[];
  busy: boolean;
  refresh: number;
  action: (fn: () => Promise<void>) => Promise<void>;
  reloadQueue: () => Promise<void>;
  onError: (error: unknown) => void;
  openTicket: (ticket: string) => void;
  member: (id: string) => string;
};
type Run = {
  run_id: string;
  title: string;
  status: "queued" | "failed" | "complete";
  created_at: number;
};
type Result = Run & { report: Report | null; created_by: string };
const sources = ["orders", "payments", "settlements"] as const;
const date = (seconds: number) => new Date(seconds * 1000).toLocaleString();
const file = (name: string) => "/reconcile-" + name + ".csv";
const money = (value?: string | null) =>
  value ? "৳" + value.replace(/\B(?=(\d{3})+\.)/g, ",") : "—";

export default function Reconciliation(props: Props) {
  const { root, busy, refresh, action, onError, uid } = props;
  const path = root + "/reconciliations";
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [selected, select] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [revision, reload] = useState(0);
  const [failed, setFailed] = useState(false);
  const [adding, setAdding] = useState(false);

  useEffect(() => {
    let active = true;
    let timer: number;
    setFailed(false);
    async function read() {
      try {
        const list = await api<Run[]>(path);
        if (!active) return;
        setRuns(list);
        const id = selected || list[0]?.run_id;
        if (!id || adding) return;
        async function check() {
          try {
            const data = await api<Result>(path + "/" + id);
            if (!active) return;
            setResult(data);
            if (data.status === "queued") {
              timer = window.setTimeout(
                check,
                Date.now() / 1000 - data.created_at > 60 ? 8000 : 1800,
              );
            }
          } catch (e) {
            if (active) {
              setFailed(true);
              onError(e);
            }
          }
        }
        await check();
      } catch (e) {
        if (active) {
          setFailed(true);
          onError(e);
        }
      }
    }
    void read();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [path, selected, revision, refresh, adding]);

  function submit(form: FormData | null) {
    void action(async () => {
      const body: Record<string, string> = {};
      if (form) body.title = String(form.get("title")).trim();
      else body.title = "Sample comparison";
      for (const name of sources) {
        if (form) {
          const input = form.get(name);
          if (input instanceof File && input.name)
            body[name] = await readCsvFile(input);
        } else {
          const response = await fetch(file(name));
          if (!response.ok)
            throw Error("Sample files unavailable. Please try again.");
          body[name] = await response.text();
        }
      }
      const data = await api<{ run_id: string }>(path, "POST", body);
      setResult(null);
      setRuns(null);
      setAdding(false);
      select(data.run_id);
    });
  }

  if (failed)
    return (
      <section className="card">
        <h3>Reports unavailable</h3>
        <button onClick={() => reload((n) => n + 1)}>Try again</button>
      </section>
    );
  if (!runs)
    return (
      <div className="card">
        <Skeleton label="Loading comparisons" />
      </div>
    );
  if (!runs.length || adding)
    return (
      <section className="card csv comparison">
        <div className="row">
          <div>
            <h2>New comparison</h2>
            <p>
              Use synthetic BDT records. Your payment ledger stays unchanged.
            </p>
          </div>
          <button disabled={busy} onClick={() => submit(null)}>
            <FlaskConical size={16} /> Run sample
          </button>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submit(new FormData(e.currentTarget));
          }}
        >
          <label>
            Report name
            <input
              required
              maxLength={80}
              name="title"
              placeholder="December payouts"
            />
          </label>
          <div className="csv-grid">
            {sources.map((name) => (
              <div key={name} className="comparison-source">
                <label>
                  <span>
                    <FileSpreadsheet size={16} />
                    {name === "orders"
                      ? "Orders"
                      : name === "payments"
                        ? "Payments"
                        : "Settlements (optional)"}
                  </span>
                  <input
                    type="file"
                    name={name}
                    accept=".csv,text/csv"
                    required={name !== "settlements"}
                  />
                </label>
                <a href={file(name)} download>
                  Download {name} template
                </a>
              </div>
            ))}
          </div>
          <div className="csv-note">
            Each UTF-8 CSV can contain up to 1,000 records and 1 MiB. Include
            time zones in timestamps. We check payment references, then order
            IDs, then customer and amount within 24 hours. Uncertain matches go
            to review.
          </div>
          <div className="csv-buttons">
            <button className="primary" disabled={busy}>
              <Scale size={17} /> {busy ? "Preparing…" : "Compare files"}
            </button>
            {!!runs.length && (
              <button
                disabled={busy}
                type="button"
                onClick={() => setAdding(false)}
              >
                Cancel
              </button>
            )}
          </div>
        </form>
      </section>
    );
  const id = selected || runs[0].run_id;
  return (
    <div className={props.compact ? "comparison compact-rows" : "comparison"}>
      <div className="row report-picker">
        <select
          aria-label="Report history"
          value={id}
          disabled={busy}
          onChange={(e) => {
            setResult(null);
            select(e.target.value);
          }}
        >
          {runs.map((r) => (
            <option value={r.run_id} key={r.run_id}>
              {r.title} · {date(r.created_at)}
            </option>
          ))}
        </select>
        <button
          className="primary"
          disabled={busy}
          onClick={() => setAdding(true)}
        >
          <Plus size={17} /> New comparison
        </button>
      </div>
      {!result || result.run_id !== id ? (
        <div className="card">
          <Skeleton label="Loading report" />
        </div>
      ) : result.report ? (
        <Results
          key={id}
          report={result.report}
          path={path + "/" + id}
          props={props}
          reload={() => reload((n) => n + 1)}
        />
      ) : (
        <section className="card" role="status">
          {result.status === "failed" ? (
            <p>
              Comparison failed. Start a new comparison with the source files.
            </p>
          ) : (
            <>
              <h3>Comparing records…</h3>
              <p>You can leave this page and return to the report later.</p>
              {result.created_by === uid &&
                Date.now() / 1000 - result.created_at >= 60 && (
                  <button
                    disabled={busy}
                    onClick={() =>
                      void action(async () => {
                        await api(path + "/" + id + "/retry", "POST");
                        reload((n) => n + 1);
                      })
                    }
                  >
                    Retry comparison
                  </button>
                )}
            </>
          )}
        </section>
      )}
    </div>
  );
}

function Summary({ report }: { report: Report }) {
  const rate = Math.round((report.clean / report.payments) * 1000) / 10;
  const metrics = [
    ["Total charged", money(report.total)],
    ["Matched", money(report.matched)],
    ["Unmatched", money(report.unmatched)],
    ["Outstanding settlements", money(report.outstanding)],
    ["Potential excess", money(report.excess)],
    ["Payments matched", rate + "%"],
  ];
  return (
    <>
      <section className="card">
        <div className="row">
          <h2>Comparison summary</h2>
          <small>
            {report.orders} orders · {report.payments} payments ·{" "}
            {report.settlements} settlement records
          </small>
        </div>
        <dl className="comparison-metrics">
          {metrics.map(([name, value]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
        <p>
          Amounts in BDT cover successful charges. {report.clean} of{" "}
          {report.payments} payment records passed all available checks.{" "}
          {report.checked
            ? "Settlement checks covered " + report.checked + " charges."
            : "No charges checked for settlement."}
        </p>
      </section>
      <section className="card">
        <h3>Discrepancies by gateway</h3>
        <div className="gateway-list">
          {Object.entries(report.gateways).map(([gateway, stats]) => (
            <div className="gateway" key={gateway}>
              <b>{gateway}</b>
              <span aria-hidden="true">
                <i
                  style={{ width: (100 * stats.issues) / stats.count + "%" }}
                />
              </span>
              <small>
                {stats.issues} of {stats.count} flagged
              </small>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}

function Results({
  report,
  path,
  props,
  reload,
}: {
  report: Report;
  path: string;
  props: Props;
  reload: () => void;
}) {
  const pending = (r: Entry) => r.issues.length > 0 && !r.review;
  const count = report.rows.filter(pending).length;
  const [filter, setFilter] = useState(count ? "pending" : "all");
  const [query, search] = useState("");
  const [gateway, selectGateway] = useState("");
  const [page, setPage] = useState(0);
  const [entry, inspect] = useState<Entry | null>(null);
  const rows = report.rows.filter((r) => {
    if (filter === "pending" && !pending(r)) return false;
    if (filter === "reviewed" && !r.review) return false;
    if (filter === "matched" && r.issues.length) return false;
    if (gateway && gateway !== r.gateway) return false;
    return [
      r.transaction_id,
      r.customer_id,
      r.order_id,
      r.payment_reference,
      ...r.issues,
      r.review?.ticket_id,
    ]
      .join(" ")
      .toLowerCase()
      .includes(query.trim().toLowerCase());
  });
  const offset =
    Math.min(page, Math.max(0, Math.ceil(rows.length / 10) - 1)) * 10;

  function download() {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([exportCsv(report.rows)], { type: "text/csv;charset=utf-8" }),
    );
    link.download = "reconciliation-" + path.split("/").pop() + ".csv";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
  return (
    <>
      <Summary report={report} />
      <section className="card">
        <div className="row toolbar">
          <div>
            <h2>Record review</h2>
            <small>{count} left to review</small>
          </div>
          <button onClick={download}>
            <Download size={16} /> Export all CSV
          </button>
        </div>
        <div className="comparison-filters">
          <label className="search">
            <Search size={16} />
            <input
              placeholder="Search ID, reference or issue"
              aria-label="Search records"
              value={query}
              onChange={(e) => {
                search(e.target.value);
                setPage(0);
              }}
            />
          </label>
          <select
            aria-label="Review status"
            value={filter}
            onChange={(e) => {
              setFilter(e.target.value);
              setPage(0);
            }}
          >
            <option value="pending">Needs review</option>
            <option value="reviewed">Reviewed</option>
            <option value="matched">Matched</option>
            <option value="all">All records</option>
          </select>
          <select
            aria-label="Gateway"
            value={gateway}
            onChange={(e) => {
              selectGateway(e.target.value);
              setPage(0);
            }}
          >
            <option value="">All gateways</option>
            {Object.keys(report.gateways).map((g) => (
              <option key={g}>{g}</option>
            ))}
          </select>
        </div>
        {rows.slice(offset, offset + 10).map((r) => (
          <button
            key={r.row_id}
            className="comparison-row"
            onClick={() => inspect(r)}
          >
            <span>
              <b>{r.transaction_id || r.order_id}</b>
              <small>
                {[r.gateway, r.transaction_id && r.order_id, r.customer_id]
                  .filter(Boolean)
                  .join(" · ") || "Settlement"}
              </small>
            </span>
            <span>
              <b className={pending(r) ? "needs-review" : "payment-success"}>
                {r.review?.ticket_id ||
                  (r.review ? "Reviewed" : r.issues[0] || "Matched")}
              </b>
              <small>
                {r.review
                  ? r.issues.join(" · ")
                  : r.issues.slice(1).join(" · ") || r.method}
              </small>
            </span>
            <b className="money">
              {money(r.amount || r.expected || r.settled_amount)}
            </b>
            <ChevronRight size={16} />
          </button>
        ))}
        {!rows.length && (
          <div className="empty">
            <p>
              {filter === "pending" && !count
                ? "All discrepancies reviewed."
                : "No records match these filters."}
            </p>
            <button
              onClick={() => {
                search("");
                setFilter("all");
                selectGateway("");
                setPage(0);
              }}
            >
              Show all records
            </button>
          </div>
        )}
        {rows.length > 10 && (
          <div className="row pager">
            <button disabled={!offset} onClick={() => setPage(offset / 10 - 1)}>
              Previous
            </button>
            <small>
              {offset + 1}–{Math.min(offset + 10, rows.length)} of {rows.length}
            </small>
            <button
              disabled={offset + 10 >= rows.length}
              onClick={() => setPage(offset / 10 + 1)}
            >
              Next
            </button>
          </div>
        )}
      </section>
      {entry && (
        <Review
          entry={entry}
          path={path}
          close={() => inspect(null)}
          props={props}
          reload={reload}
        />
      )}
    </>
  );
}

function Review({
  entry,
  path,
  props,
  close,
  reload,
}: {
  entry: Entry;
  path: string;
  props: Props;
  close: () => void;
  reload: () => void;
}) {
  const [ticket, setTicket] = useState(false);
  const [error, setError] = useState("");
  const { busy, customers, member, action, openTicket, reloadQueue } = props;
  const review = entry.review;
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setError("");
    void action(async () => {
      let saved: Decision;
      try {
        saved = await api<Decision>(path + "/reviews/" + entry.row_id, "POST", {
          note: form.get("note"),
          create_ticket: ticket,
          customer_id: form.get("customer") || null,
        });
      } catch (err) {
        if (err instanceof ApiError && [401, 403, 404].includes(err.status))
          throw err;
        if (err instanceof ApiError && err.status === 409) {
          close();
          reload();
          throw Error(
            "This discrepancy was already reviewed. The report has been refreshed.",
          );
        }
        setError(err instanceof Error ? err.message : "Could not save review.");
        return;
      }
      close();
      reload();
      if (saved.ticket_id) {
        await reloadQueue();
        openTicket(saved.ticket_id);
      }
    });
  }
  return (
    <Dialog
      title={entry.transaction_id || entry.order_id || "Record"}
      className="comparison-review"
      close={() => {
        if (!busy) close();
      }}
    >
      <p className="csv-note">
        {entry.issues.join(" · ") || "Matched by " + entry.method}
      </p>
      <dl>
        {keys.map(
          (k) =>
            entry[k] && (
              <div key={k}>
                <dt>{fields[k]}</dt>
                <dd>{entry[k]}</dd>
              </div>
            ),
        )}
      </dl>
      {!!entry.candidates?.length && (
        <p>
          Possible orders ({entry.candidate_count}) ·{" "}
          {entry.candidates.join(", ")}
          {(entry.candidate_count || 0) > 10 && " … (first 10 shown)"}
        </p>
      )}
      {review ? (
        <>
          <h3>Reviewed by {member(review.reviewed_by)}</h3>
          <small>{date(review.reviewed_at)}</small>
          <p>{review.note}</p>
          {review.ticket_id && (
            <button
              className="primary"
              onClick={() => {
                close();
                openTicket(review.ticket_id!);
              }}
            >
              Open {review.ticket_id}
            </button>
          )}
        </>
      ) : (
        !!entry.issues.length && (
          <form onSubmit={submit}>
            <label>
              Review note
              <textarea
                name="note"
                rows={3}
                required
                maxLength={800}
                placeholder="Record what you verified or what needs investigation."
              />
            </label>
            <label>
              Decision
              <select
                value={ticket ? "ticket" : "review"}
                onChange={(e) => setTicket(e.target.value === "ticket")}
              >
                <option value="review">Mark reviewed</option>
                <option value="ticket">Create investigation ticket</option>
              </select>
            </label>
            {ticket && (
              <label>
                Customer
                <select name="customer">
                  <option value="">
                    Create new customer
                    {entry.customer_id ? " · " + entry.customer_id : ""}
                  </option>
                  {customers.map((c) => (
                    <option key={c.customer_id} value={c.customer_id}>
                      {c.name} · {c.customer_id.slice(0, 8)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <small>
              Decisions are final for this report.{" "}
              {ticket
                ? "The review note will be included in the ticket."
                : "This closes the review without creating a ticket."}
            </small>
            {error && (
              <div className="alert" role="alert">
                {error}
              </div>
            )}
            <button className="primary" disabled={busy}>
              {busy ? "Saving…" : ticket ? "Create ticket" : "Save review"}
            </button>
          </form>
        )
      )}
    </Dialog>
  );
}
