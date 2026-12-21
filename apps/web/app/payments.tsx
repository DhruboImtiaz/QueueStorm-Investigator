"use client";
import Skeleton from "./skeleton";
import { useEffect, useState, type FormEvent } from "react";
import { ChevronDown, FlaskConical, Search } from "lucide-react";
import Imports from "./imports";
import { api, type Customer } from "./api";

type Payment = {
  customer_id: string;
  customer: string;
  transaction_id: string;
  order_id: string | null;
  payment_reference: string;
  gateway: string;
  counterparty: string;
  occurred_at: string;
  kind: string;
  status: string;
  amount: string;
  currency: string | null;
  settlement_status: string | null;
  refund_status: string | null;
  source: "account" | "simulator" | "csv";
};
type Page = { items: Payment[]; has_more: boolean };
type Batch = {
  cases: { ticket_id: string; customer_id: string; payments: number }[];
};
const scenarios = {
  failed: "Failed payment",
  duplicate: "Duplicate charge",
  delayed_refund: "Delayed refund",
  missing_confirmation: "Missing confirmation",
  outage: "Gateway outage",
  settlement_delay: "Settlement delay",
  suspicious_activity: "Suspicious transfer",
  normal: "Successful payment",
};
type Props = {
  root: string;
  customers: Customer[];
  busy: boolean;
  refresh: number;
  action: (fn: () => Promise<void>) => Promise<void>;
  reloadQueue: () => Promise<void>;
  onError: (error: unknown) => void;
  openTicket: (ticket: string) => void;
};
export default function Payments({
  root,
  customers,
  busy,
  refresh,
  action,
  reloadQueue,
  onError,
  openTicket,
}: Props) {
  const [revision, setRevision] = useState(0);
  const [simulation, setSimulation] = useState(false);
  const [batch, setBatch] = useState<Batch | null>(null);
  const [query, setQuery] = useState("");
  const [customer, setCustomer] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Page | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let valid = true;
    setPage(null);
    setLoading(true);
    const timer = window.setTimeout(
      () => {
        const filters = new URLSearchParams({
          q: query,
          offset: String(offset),
        });
        if (customer) filters.set("customer_id", customer);
        api<Page>(root + "/transactions?" + filters)
          .then((result) => {
            if (valid) setPage(result);
          })
          .catch((error) => {
            if (valid) onError(error);
          })
          .finally(() => {
            if (valid) setLoading(false);
          });
      },
      query ? 220 : 0,
    );
    return () => {
      valid = false;
      window.clearTimeout(timer);
    };
  }, [root, query, customer, offset, batch, refresh, revision]);

  function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    void action(async () => {
      const result = await api<Batch>(root + "/simulations", "POST", {
        scenario: fields.get("scenario"),
        amount: fields.get("amount"),
        count: Number(fields.get("count")),
      });
      setSimulation(false);
      setBatch(result);
      setCustomer("");
      setOffset(0);
      setQuery("");
      await reloadQueue();
    });
  }
  return (
    <>
      <Imports
        root={root}
        customers={customers}
        busy={busy}
        action={action}
        onSaved={async (id) => {
          setBatch(null);
          setCustomer(id);
          setQuery("");
          setOffset(0);
          setRevision((n) => n + 1);
          await reloadQueue();
        }}
      />
      <section className="card simulator">
        <div className="row">
          <div>
            <h3>Payment simulator</h3>
            <small>
              Generate demo customers, payments and open tickets in this
              workspace.
            </small>
          </div>
          <button
            disabled={busy}
            aria-expanded={simulation}
            onClick={() => setSimulation(!simulation)}
          >
            <FlaskConical size={16} />
            {simulation ? "Cancel" : "Simulate payments"}
          </button>
        </div>
        {simulation && (
          <form onSubmit={generate}>
            <label>
              Scenario
              <select name="scenario">
                {Object.entries(scenarios).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Amount (BDT)
              <input
                required
                name="amount"
                defaultValue="250.50"
                type="number"
                min="0.01"
                max="99999999.99"
                step="0.01"
              />
            </label>
            <label>
              Tickets
              <input
                required
                type="number"
                name="count"
                defaultValue="1"
                min="1"
                max="20"
              />
            </label>
            <button className="primary" disabled={busy}>
              {busy ? "Creating…" : "Create demo tickets"}
            </button>
          </form>
        )}
        {batch && (
          <div className="batch" role="status">
            <span>
              Created {batch.cases.length}{" "}
              {batch.cases.length === 1 ? "ticket" : "tickets"} and{" "}
              {batch.cases.reduce((n, item) => n + item.payments, 0)} payment
              records.
            </span>
            {batch.cases.map((item) => (
              <button
                disabled={busy}
                className="link"
                key={item.ticket_id}
                onClick={() => openTicket(item.ticket_id)}
              >
                {item.ticket_id}
              </button>
            ))}
          </div>
        )}
      </section>
      <section className="card ledger">
        <div className="payment-filters">
          <label className="search">
            <Search size={16} />
            <input
              aria-label="Search payments"
              placeholder="Search payments"
              title="Search by reference, merchant, status or ID"
              maxLength={100}
              value={query}
              onChange={(e) => {
                setOffset(0);
                setQuery(e.target.value);
              }}
            />
          </label>
          <select
            aria-label="Filter by customer"
            value={customer}
            onChange={(e) => {
              setOffset(0);
              setCustomer(e.target.value);
            }}
          >
            <option value="">All customers</option>
            {customers.map((c) => (
              <option key={c.customer_id} value={c.customer_id}>
                {c.name} · {c.customer_id.slice(0, 8)}
              </option>
            ))}
          </select>
        </div>
        {loading ? (
          <Skeleton label="Loading payments" />
        ) : (
          page &&
          (!page.items.length ? (
            <div className="empty">
              <h3>
                {query || customer || offset
                  ? "No matching payments"
                  : "No payments yet"}
              </h3>
              <p>
                {query || customer || offset
                  ? "Try another search or clear the customer filter."
                  : "Import a CSV or run a simulation to try a sample payment."}
              </p>
            </div>
          ) : (
            page.items.map((p) => (
              <details key={p.customer_id + ":" + p.transaction_id}>
                <summary>
                  <div>
                    <b>{p.payment_reference}</b>
                    <small>{p.customer}</small>
                  </div>
                  <div>
                    {p.counterparty}
                    <small>
                      {p.gateway} ·{" "}
                      {p.source === "simulator"
                        ? "Simulated"
                        : p.source === "csv"
                          ? "CSV · Unverified"
                          : "Linked account"}
                    </small>
                  </div>
                  <div className="money">
                    <b>
                      {p.currency} {p.amount}
                    </b>
                    <small className={"payment-" + p.status}>{p.status}</small>
                  </div>
                  <ChevronDown size={16} />
                </summary>
                <dl>
                  {Object.entries({
                    "Transaction ID": p.transaction_id,
                    Order: p.order_id,
                    Type: p.kind,
                    Time: p.occurred_at,
                    Settlement: p.settlement_status,
                    Refund: p.refund_status,
                    "Customer ID": p.customer_id,
                    Currency: p.currency,
                  }).map(([key, value]) => (
                    <div key={key}>
                      <dt>{key}</dt>
                      <dd>
                        {value && (key === "Settlement" || key === "Type")
                          ? value.replaceAll("_", " ")
                          : value || "Not recorded"}
                      </dd>
                    </div>
                  ))}
                </dl>
              </details>
            ))
          ))
        )}
        {page && (offset > 0 || page.has_more) && (
          <div className="row pager">
            <button disabled={!offset} onClick={() => setOffset(offset - 25)}>
              Previous
            </button>
            <small>Page {offset / 25 + 1}</small>
            <button
              disabled={!page.has_more}
              onClick={() => setOffset(offset + 25)}
            >
              Next
            </button>
          </div>
        )}
      </section>
    </>
  );
}
