import Skeleton from "./skeleton";
import { useEffect, useState } from "react";
import { api, states, type Customer, type Ticket } from "./api";
import { Upload, type Action } from "./evidence";
import Appearance from "./appearance";
import Brand from "./brand";

type Grant = { access_id: string; customer_id: string; email: string };
type Shop = { name: string; access_id: string };
type Complaint = Pick<
  Ticket,
  | "ticket_id"
  | "complaint"
  | "status"
  | "revision"
  | "created_at"
  | "resolution"
>;
type Case = Complaint & {
  files: { slot: number; file_name: string }[];
  messages: { action: string; reason: string; created_at: number }[];
};

export function PortalAccess({
  root,
  customers,
  busy,
  action,
}: {
  root: string;
  customers: Customer[];
  busy: boolean;
  action: Action;
}) {
  const [list, setList] = useState<Grant[]>([]);
  const path = root + "/portal";
  const refresh = async () => setList(await api<Grant[]>(path));
  useEffect(() => {
    void action(refresh);
  }, [path]);
  return (
    <section className="card portal-access">
      <h3>Customer portal access</h3>
      <p>
        Verify the customer's identity before linking a confirmed sign-in email.
        They can submit and follow their own complaints here. No email is sent.
      </p>
      {list.map((g) => (
        <div className="person" key={g.access_id}>
          <div>
            <b>
              {customers.find((c) => c.customer_id === g.customer_id)?.name}
            </b>
            <small>{g.email}</small>
          </div>
          <button
            disabled={busy}
            onClick={() => {
              if (
                window.confirm(
                  "Revoke this grant? A new grant will not restore access to old complaints.",
                )
              )
                void action(async () => {
                  await api(path + "/" + g.access_id, "DELETE");
                  await refresh();
                });
            }}
          >
            Revoke
          </button>
        </div>
      ))}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const body = Object.fromEntries(new FormData(form));
          void action(async () => {
            await api(path, "POST", body);
            form.reset();
            await refresh();
          });
        }}
      >
        <label>
          Workspace customer
          <select required name="customer_id" defaultValue="">
            <option value="" disabled>
              Choose customer
            </option>
            {customers
              .filter((c) => !list.some((g) => g.customer_id === c.customer_id))
              .map((c) => (
                <option key={c.customer_id} value={c.customer_id}>
                  {c.name} · {c.customer_id.slice(0, 8)}
                </option>
              ))}
          </select>
        </label>
        <label>
          Customer sign-in email
          <input type="email" name="email" maxLength={254} required />
        </label>
        <button disabled={busy} className="primary">
          Grant portal access
        </button>
      </form>
    </section>
  );
}

export default function Portal({
  back,
  logout,
}: {
  back: () => void;
  logout: () => void;
}) {
  const [shops, setShops] = useState<Shop[]>([]),
    [active, setActive] = useState(""),
    [items, setItems] = useState<Complaint[]>([]),
    [current, setCurrent] = useState<Case | null>(null);
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [ready, setReady] = useState(false);
  const root = "/portal/" + active + "/tickets";
  const path = root + "/" + current?.ticket_id;
  async function action(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Try again.");
      if (
        e instanceof Error &&
        "status" in e &&
        [401, 403, 404].includes(Number(e.status))
      ) {
        setCurrent(null);
        setItems([]);
        setActive("");
        setShops([]);
      }
    } finally {
      setBusy(false);
    }
  }
  async function select(id: string) {
    setCurrent(null);
    setItems([]);
    setReady(false);
    setActive(id);
    if (id) setItems(await api<Complaint[]>("/portal/" + id + "/tickets"));
    setReady(true);
  }
  useEffect(() => {
    void action(async () => {
      const data = await api<Shop[]>("/portal");
      setShops(data);
      await select(data[0]?.access_id || "");
    });
  }, []);
  async function refresh(url = path) {
    const data = await api<Case>(url);
    setCurrent(data);
    setItems((prev) =>
      prev.map((t) => (t.ticket_id === data.ticket_id ? data : t)),
    );
  }
  return (
    <main className="customer-portal">
      <header>
        <Brand />
        <Appearance />
        <button onClick={back}>Back to workspace</button>
        <button onClick={logout}>Sign out</button>
      </header>
      <div className="content">
        <div className="row">
          <h1>Customer portal</h1>
          {shops.length > 0 && (
            <select
              value={active}
              aria-label="Support team"
              disabled={busy}
              onChange={(e) => action(() => select(e.target.value))}
            >
              {shops.map((s) => (
                <option value={s.access_id} key={s.access_id}>
                  {s.name}
                </option>
              ))}
            </select>
          )}
        </div>
        {error && (
          <div role="alert" className="alert">
            {error}
          </div>
        )}
        {!ready && !error && (
          <div className="card">
            <Skeleton label="Opening your portal" />
          </div>
        )}
        {ready && !active && !error && (
          <p>
            Ask the workspace owner to grant access to your confirmed sign-in
            email.
          </p>
        )}
        {ready && active && (
          <div className="portal-grid">
            <section className="card">
              <div className="row">
                <h3>My complaints</h3>
                <button onClick={() => setCurrent(null)} disabled={busy}>
                  New complaint
                </button>
              </div>
              {!items.length && (
                <p>Your submitted complaints will appear here.</p>
              )}
              {items.map((t) => (
                <button
                  className="complaint-choice"
                  aria-pressed={current?.ticket_id === t.ticket_id}
                  key={t.ticket_id}
                  disabled={busy}
                  onClick={() =>
                    action(() => refresh(root + "/" + t.ticket_id))
                  }
                >
                  <b>
                    {t.ticket_id} · {states[t.status]}
                  </b>
                  <small>{t.complaint.slice(0, 90)}</small>
                </button>
              ))}
            </section>
            <section className="card">
              {!current ? (
                <>
                  <h3>Report a payment issue</h3>
                  <p>
                    Use synthetic examples only. Never include a password,
                    security code or card number.
                  </p>
                  <form
                    key={active}
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = e.currentTarget;
                      const body = Object.fromEntries(new FormData(form));
                      void action(async () => {
                        const created = await api<{ ticket_id: string }>(
                          root,
                          "POST",
                          body,
                        );
                        form.reset();
                        const saved = await api<Case>(
                          root + "/" + created.ticket_id,
                        );
                        setItems((prev) => [saved, ...prev]);
                        setCurrent(saved);
                      });
                    }}
                  >
                    <label>
                      Payment reference (optional)
                      <input
                        name="reference"
                        maxLength={100}
                        placeholder="PAY-101"
                      />
                    </label>
                    <label>
                      What happened?
                      <textarea
                        name="complaint"
                        rows={5}
                        required
                        maxLength={7800}
                      />
                    </label>
                    <small>You can attach a receipt after submission.</small>
                    <button disabled={busy} className="primary">
                      Submit complaint
                    </button>
                  </form>
                </>
              ) : (
                <div key={current.ticket_id}>
                  <div className="row">
                    <h3>{current.ticket_id}</h3>
                    <button disabled={busy} onClick={() => action(refresh)}>
                      Refresh status
                    </button>
                  </div>
                  <span className="badge" data-status={current.status}>
                    <i />
                    {states[current.status]}
                  </span>
                  <p>{current.complaint}</p>
                  {current.messages.map((m, i) => (
                    <div className="record" key={i}>
                      <b>
                        {m.action === "request"
                          ? "Support request"
                          : m.action === "reply"
                            ? "Your reply"
                            : "Reopened"}
                      </b>
                      <small>
                        {new Date(m.created_at * 1000).toLocaleString()}
                      </small>
                      <p>{m.reason}</p>
                    </div>
                  ))}
                  {current.resolution && (
                    <>
                      <h4>Resolution</h4>
                      <p>{current.resolution}</p>
                    </>
                  )}
                  {current.files.map((f) => (
                    <small key={f.slot}>Attached · {f.file_name}</small>
                  ))}
                  {!["review", "resolved", "closed"].includes(
                    current.status,
                  ) && (
                    <Upload
                      root={path}
                      action={action}
                      busy={busy}
                      refresh={refresh}
                    />
                  )}
                  {["resolved", "awaiting_customer"].includes(
                    current.status,
                  ) && (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        const text = new FormData(e.currentTarget).get("text");
                        void action(async () => {
                          await api(path + "/respond", "POST", {
                            action:
                              current.status === "resolved"
                                ? "reopen"
                                : "reply",
                            text,
                            revision: current.revision,
                          });
                          await refresh();
                        });
                      }}
                    >
                      <label>
                        {current.status === "resolved"
                          ? "What is still unresolved?"
                          : "Your response"}
                        <textarea required name="text" maxLength={3000} />
                      </label>
                      <button className="primary" disabled={busy}>
                        {current.status === "resolved"
                          ? "Reopen complaint"
                          : "Send response"}
                      </button>
                    </form>
                  )}
                </div>
              )}
            </section>
          </div>
        )}
      </div>
    </main>
  );
}
