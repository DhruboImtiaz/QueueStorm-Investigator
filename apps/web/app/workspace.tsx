"use client";
import Skeleton from "./skeleton";
import { useEffect, useState, useRef, type FormEvent } from "react";
import {
  MessagesSquare,
  PanelLeft,
  PanelLeftClose,
  PanelLeftOpen,
  ArrowRight,
  ChevronRight,
  ClipboardCopy,
  CreditCard,
  Scale,
  Inbox,
  LayoutDashboard,
  LogOut,
  Plus,
  RefreshCw,
  Settings2,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import {
  api,
  ApiError,
  roles,
  states,
  type Customer,
  type Detail,
  type Org,
  type Profile,
  type Team,
  type QueueTicket,
} from "./api";
import QueueFilters from "./queue-filters";
import { blank, matches } from "./filters";
import CommandPalette, { type Command } from "./command-palette";
import Dialog from "./dialog";
import Analytics from "./analytics";
import Appearance from "./appearance";
import Brand from "./brand";
import Payments from "./payments";
import Reconciliation from "./reconciliation";
import CaseDesk, { Deadline } from "./case-desk";
import { PortalAccess } from "./portal";

type Props = {
  profile: Profile;
  org: Org;
  select: (id: string) => void;
  create: () => void;
  reload: () => void;
  logout: () => void;
  portal: () => void;
};
const nav = [
  ["Overview", LayoutDashboard],
  ["Tickets", Inbox],
  ["Payments", CreditCard],
  ["Reconciliation", Scale],
  ["Team", Users],
  ["Settings", Settings2],
] as const;
function Choices() {
  return (
    <>
      <option value="agent">Support agent</option>
      <option value="manager">Manager</option>
    </>
  );
}
export default function Workspace({
  org,
  profile,
  select,
  create,
  reload,
  logout,
  portal,
}: Props) {
  const [compactRows, setCompactRows] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const ticketRequest = useRef(0);
  const drawer = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    try {
      setCompactRows(localStorage.getItem("qs-density") === "compact");
      setCollapsed(localStorage.getItem("qs-sidebar-collapsed") === "true");
    } catch {
      // The preference is optional when browser storage is blocked.
    }
    const narrowScreen = window.matchMedia("(max-width: 980px)");
    const closeOnDesktop = () => {
      if (!narrowScreen.matches) drawer.current?.close();
    };
    narrowScreen.addEventListener("change", closeOnDesktop);
    return () => narrowScreen.removeEventListener("change", closeOnDesktop);
  }, []);

  function toggleSidebar() {
    setCollapsed(!collapsed);
    try {
      localStorage.setItem("qs-sidebar-collapsed", String(!collapsed));
    } catch {
      // Keep the in-memory preference for this visit.
    }
  }

  const [paymentRefresh, setPaymentRefresh] = useState(0);
  const [tab, setTab] = useState("Overview"),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false),
    [loadState, setLoadState] = useState<"loading" | "ready" | "failed">(
      "loading",
    );
  const [tickets, setTickets] = useState<QueueTicket[]>([]),
    [team, setTeam] = useState<Team>({ members: [], invitations: [] }),
    [customers, setCustomers] = useState<Customer[]>([]);
  const [filter, setFilter] = useState(blank),
    [modal, setModal] = useState(""),
    [detail, setDetail] = useState<Detail | null>(null);
  const [share, setShare] = useState(""),
    [customer, setCustomer] = useState("");
  const owner = org.role === "owner",
    manage = org.role !== "agent",
    root = "/organizations/" + org.org_id;
  const isOverview = tab === "Overview",
    isQueue = isOverview || tab === "Tickets";
  const filtered = tickets.filter((t) => matches(t, filter));
  const member = (id: string | null) =>
    team.members.find((m) => m.user_id === id)?.display_name || "Unassigned";
  const title = modal === "view" ? detail?.ticket_id || "Ticket" : modal;
  const activeTicket = "/tickets/" + detail?.ticket_id;
  async function load() {
    const [queue, people, clients] = await Promise.all([
      api<QueueTicket[]>(root + "/tickets"),
      api<Team>(root + "/team"),
      manage ? api<Customer[]>(root + "/customers") : Promise.resolve([]),
    ]);
    setTickets(queue);
    setTeam(people);
    setCustomers(clients);
    setLoadState("ready");
  }
  function refreshWorkspace() {
    return action(async () => {
      reload();
      await load();
      setPaymentRefresh((n) => n + 1);
    });
  }
  function handleFailure(e: unknown) {
    if (e instanceof ApiError && [401, 403, 404].includes(e.status)) {
      // A removed member or reassigned agent may still have a ticket open.
      setDetail(null);
      setTab("Overview");
      setModal("");
      setShare("");
      setCustomer("");
      setLoadState("failed");
      setTickets([]);
      setTeam({ members: [], invitations: [] });
      setCustomers([]);
      reload();
      setError(
        "Access may have changed. Refresh to reload the available records.",
      );
      return;
    }
    setError(e instanceof Error ? e.message : "Request failed");
  }
  useEffect(() => {
    load().catch((e) => {
      setLoadState("failed");
      handleFailure(e);
    });
  }, [root]);
  async function action(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
    } catch (e) {
      handleFailure(e);
    } finally {
      setBusy(false);
    }
  }
  function close() {
    if (!busy) {
      ticketRequest.current++;
      setModal("");
      setDetail(null);
      setShare("");
      setCustomer("");
      setError("");
    }
  }
  function go(page: string, status = "") {
    setFilter({ ...blank, status });
    setTab(page);
    setNotice("");
    setError("");
  }
  function form(fn: (fields: Record<string, string>) => Promise<void>) {
    return (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      const el = e.currentTarget;
      const data = Object.fromEntries(new FormData(el)) as Record<
        string,
        string
      >;
      void action(async () => {
        await fn(data);
        if (el.elements.namedItem("text")) el.reset();
      });
    };
  }
  async function update(path: string, method: string, body?: unknown) {
    await api(root + path, method, body);
    await load();
    if (detail) setDetail(await api<Detail>(root + activeTicket));
  }
  const feedback = error ? (
    <div className="alert" role="alert">
      {error}
    </div>
  ) : notice ? (
    <p role="status">{notice}</p>
  ) : null;
  async function openTicket(id: string) {
    const request = ++ticketRequest.current;
    setError("");
    setNotice("");
    setModal("loading");
    try {
      const data = await api<Detail>(root + "/tickets/" + id);
      if (request !== ticketRequest.current) return;
      setDetail(data);
      setModal("view");
    } catch (error) {
      if (request !== ticketRequest.current) return;
      setModal("");
      handleFailure(error);
    }
  }
  const pages = nav.filter(
    ([name]) => manage || (name !== "Payments" && name !== "Reconciliation"),
  );
  const commands: Command[] = pages.map(([name, icon]) => ({
    label: name,
    hint: "Workspace",
    icon,
    run: () => go(name),
  }));
  commands.push({
    label: "Customer portal",
    hint: "Customer view",
    icon: MessagesSquare,
    run: portal,
  });
  if (loadState === "ready") {
    if (manage)
      commands.push({
        label: "New ticket",
        hint: "Create",
        icon: Plus,
        run: () => setModal("New ticket"),
      });
    if (owner)
      commands.push({
        label: "Invite teammate",
        hint: "Team",
        icon: UserPlus,
        run: () => setModal("Invite teammate"),
      });
    for (const ticket of tickets)
      commands.push({
        label: ticket.ticket_id,
        hint: ticket.customer + " · " + states[ticket.status],
        icon: Inbox,
        run: () => void openTicket(ticket.ticket_id),
      });
  }

  function sidebar(mobile: boolean) {
    const compact = !mobile && collapsed;
    const toggleLabel = mobile
      ? "Close sidebar"
      : compact
        ? "Expand sidebar"
        : "Collapse sidebar";
    const ToggleIcon = mobile ? X : compact ? PanelLeftOpen : PanelLeftClose;
    const closeDrawer = () => drawer.current?.close();
    return (
      <aside className="sidebar">
        <div className="sidebar-top">
          {!compact && <Brand />}
          <button
            className="icon-button"
            aria-label={toggleLabel}
            title={toggleLabel}
            aria-expanded={!compact}
            aria-controls={mobile ? "mobile-sidebar" : "workspace-nav"}
            onClick={mobile ? closeDrawer : toggleSidebar}
          >
            <ToggleIcon size={20} />
          </button>
        </div>
        {!compact && (
          <select
            aria-label="Current organization"
            value={org.org_id}
            onChange={(e) => {
              closeDrawer();
              if (e.target.value === "new") create();
              else select(e.target.value);
            }}
            disabled={busy}
          >
            {profile.organizations.map((o) => (
              <option key={o.org_id} value={o.org_id}>
                {o.name}
              </option>
            ))}
            <option value="new">+ New workspace</option>
          </select>
        )}
        <nav id={mobile ? undefined : "workspace-nav"} aria-label="Workspace">
          {pages.map(([name, Icon]) => (
            <button
              key={name}
              aria-label={name}
              title={compact ? name : undefined}
              aria-current={tab === name ? "page" : undefined}
              onClick={() => {
                closeDrawer();
                go(name);
              }}
            >
              <Icon size={19} />
              {!compact && name}
            </button>
          ))}
        </nav>
        <button
          className="portal-link"
          aria-label="Customer portal"
          title={compact ? "Customer portal" : undefined}
          onClick={() => {
            closeDrawer();
            portal();
          }}
        >
          <MessagesSquare size={19} />
          {!compact && "Customer portal"}
        </button>
        <div className="identity">
          {!compact && (
            <>
              <span className="avatar">{profile.name[0]?.toUpperCase()}</span>
              <div>
                <b>{profile.name}</b>
                <small>{roles[org.role]}</small>
              </div>
            </>
          )}
          <button
            className="icon-button"
            aria-label="Sign out"
            title="Sign out"
            onClick={logout}
          >
            <LogOut size={18} />
          </button>
        </div>
      </aside>
    );
  }

  return (
    <main className={collapsed ? "shell collapsed" : "shell"}>
      {sidebar(false)}
      <dialog
        id="mobile-sidebar"
        aria-label="Workspace navigation"
        className="drawer"
        ref={drawer}
        onClose={() => setDrawerOpen(false)}
        onClick={(event) => {
          if (event.target === event.currentTarget) drawer.current?.close();
        }}
      >
        {sidebar(true)}
      </dialog>
      <section className="desk">
        <header>
          <button
            className="icon-button mobile-menu"
            aria-label="Open sidebar"
            aria-expanded={drawerOpen}
            aria-controls="mobile-sidebar"
            onClick={() => {
              drawer.current?.showModal();
              setDrawerOpen(true);
            }}
          >
            <PanelLeft size={20} />
          </button>
          <div className="crumb">
            <span>{org.name}</span> <ChevronRight size={14} /> <b>{tab}</b>
          </div>
          <CommandPalette commands={commands} disabled={busy} />
          <Appearance />
          <button
            className="icon-button"
            aria-label="Refresh"
            title="Refresh"
            disabled={busy || loadState === "loading"}
            onClick={refreshWorkspace}
          >
            <RefreshCw size={16} />
          </button>
        </header>
        <div className="content">
          <div className="row">
            <div>
              <h1>{isOverview ? "Queue overview" : tab}</h1>
              <p>
                {isQueue
                  ? manage
                    ? "Review payment complaints across your team."
                    : "Review tickets assigned to you."
                  : tab === "Payments"
                    ? "Search transactions and inspect payment details."
                    : tab === "Reconciliation"
                      ? "Compare orders, payments and settlements across gateways."
                      : tab === "Team"
                        ? "Workspace members and access levels."
                        : "Your profile and workspace preferences."}
              </p>
            </div>
            {loadState === "ready" && manage && isQueue ? (
              <button
                className="primary"
                onClick={() => setModal("New ticket")}
              >
                <Plus size={17} />
                New ticket
              </button>
            ) : loadState === "ready" && tab === "Team" && owner ? (
              <button
                className="primary"
                onClick={() => setModal("Invite teammate")}
              >
                <UserPlus size={17} />
                Invite teammate
              </button>
            ) : null}
          </div>
          {!modal && feedback}
          {loadState === "loading" ? (
            <div className="card">
              <Skeleton label="Loading workspace" summary={isOverview} />
            </div>
          ) : loadState === "failed" ? (
            <section className="card">
              <h3>Workspace data unavailable</h3>
              <button disabled={busy} onClick={refreshWorkspace}>
                <RefreshCw size={16} />
                {busy ? "Retrying…" : "Try again"}
              </button>
            </section>
          ) : tab === "Payments" && manage ? (
            <Payments
              root={root}
              customers={customers}
              refresh={paymentRefresh}
              busy={busy}
              action={action}
              reloadQueue={load}
              onError={handleFailure}
              openTicket={openTicket}
            />
          ) : tab === "Reconciliation" && manage ? (
            <Reconciliation
              key={root}
              root={root}
              customers={customers}
              refresh={paymentRefresh}
              busy={busy}
              action={action}
              reloadQueue={load}
              onError={handleFailure}
              openTicket={openTicket}
              compact={compactRows}
              uid={profile.user_id}
              member={member}
            />
          ) : isQueue ? (
            <>
              {isOverview && (
                <div className="stats">
                  {Object.entries(states).map(([k, label]) => (
                    <button key={k} onClick={() => go("Tickets", k)}>
                      <span>
                        <i data-status={k} />
                        {label}
                      </span>
                      <strong>
                        {tickets.filter((t) => t.status === k).length}
                      </strong>
                    </button>
                  ))}
                </div>
              )}
              {isOverview && tickets.length > 0 && (
                <Analytics tickets={tickets} />
              )}
              <section className={compactRows ? "card compact-rows" : "card"}>
                <div className="row toolbar">
                  <h3>{isOverview ? "Recent tickets" : "Ticket queue"}</h3>
                  <select
                    aria-label="Ticket density"
                    title="Ticket density"
                    value={compactRows ? "compact" : "comfortable"}
                    onChange={(e) => {
                      setCompactRows(e.target.value === "compact");
                      try {
                        localStorage.setItem("qs-density", e.target.value);
                      } catch {
                        /* Session only. */
                      }
                    }}
                  >
                    <option value="comfortable">Comfortable</option>
                    <option value="compact">Compact</option>
                  </select>
                  {isOverview ? (
                    <button className="link" onClick={() => go("Tickets")}>
                      View all <ArrowRight size={14} />
                    </button>
                  ) : null}
                </div>
                {!isOverview && (
                  <QueueFilters
                    scope={profile.user_id + ":" + org.org_id}
                    filter={filter}
                    change={setFilter}
                  />
                )}
                {filtered.length === 0 ? (
                  <div className="empty">
                    <Inbox size={29} />
                    <h3>
                      {tickets.length ? "No matches" : "Your queue is clear"}
                    </h3>
                    <p>
                      {tickets.length
                        ? "Try a different search or filter."
                        : manage
                          ? "Create a ticket when a customer reports a payment issue."
                          : "Your assigned tickets will appear here."}
                    </p>
                  </div>
                ) : (
                  <div>
                    {filtered.slice(0, isOverview ? 6 : 100).map((t) => (
                      <button
                        className="ticket"
                        key={t.ticket_id}
                        disabled={busy}
                        onClick={() => void openTicket(t.ticket_id)}
                      >
                        <div className="ticket-info">
                          <small>
                            {t.ticket_id} ·{" "}
                            {new Date(t.created_at * 1000).toLocaleDateString()}
                          </small>
                          <b>{t.customer}</b>
                          <span>{t.complaint}</span>
                          <small className="routing">
                            <strong data-priority={t.priority}>
                              {t.priority}
                            </strong>{" "}
                            · {t.department.replaceAll("_", " ")} ·{" "}
                            <Deadline due={t.due_at} />
                          </small>
                        </div>
                        <span className="assignee">{member(t.assignee)}</span>
                        <span className="badge" data-status={t.status}>
                          <i />
                          {states[t.status]}
                        </span>
                        <ChevronRight size={16} />
                      </button>
                    ))}
                  </div>
                )}
              </section>
              {tickets.length >= 100 && (
                <p>
                  Showing the 100 most recent tickets. Counts and filters apply
                  to this selection.
                </p>
              )}
            </>
          ) : tab === "Team" ? (
            <>
              <section className="card">
                <h3>Members · {team.members.length}</h3>
                {team.members.map((m) => (
                  <div className="person" key={m.user_id}>
                    <span className="avatar">
                      {m.display_name[0]?.toUpperCase()}
                    </span>
                    <b>
                      {m.display_name}
                      {m.user_id === profile.user_id ? " (you)" : ""}
                    </b>
                    {owner && m.role !== "owner" ? (
                      <>
                        <select
                          disabled={busy}
                          aria-label={"Role of " + m.display_name}
                          value={m.role}
                          onChange={(e) =>
                            action(() =>
                              update("/members/" + m.user_id, "PATCH", {
                                role: e.target.value,
                              }),
                            )
                          }
                        >
                          <Choices />
                        </select>
                        <button
                          className="danger"
                          disabled={busy}
                          onClick={() => {
                            if (
                              confirm(
                                "Remove " +
                                  m.display_name +
                                  "? Their outstanding tickets will transfer to you.",
                              )
                            )
                              void action(() =>
                                update("/members/" + m.user_id, "DELETE"),
                              );
                          }}
                        >
                          Remove
                        </button>
                      </>
                    ) : (
                      <span>{roles[m.role]}</span>
                    )}
                  </div>
                ))}
              </section>
              {owner && team.invitations.length > 0 && (
                <section className="card">
                  <h3>Invitations</h3>
                  {team.invitations.map((i) => (
                    <div className="person" key={i.invite_id}>
                      <div>
                        <b>{i.email}</b>
                        <small>
                          {roles[i.role]} ·{" "}
                          {i.expires_at * 1000 < Date.now()
                            ? "Expired"
                            : "Expires " +
                              new Date(
                                i.expires_at * 1000,
                              ).toLocaleDateString()}
                        </small>
                      </div>
                      <button
                        disabled={busy}
                        onClick={() =>
                          action(() =>
                            update("/invitations/" + i.invite_id, "DELETE"),
                          )
                        }
                      >
                        Revoke
                      </button>
                    </div>
                  ))}
                </section>
              )}
            </>
          ) : (
            <div className="settings">
              {owner && (
                <PortalAccess
                  root={root}
                  customers={customers}
                  action={action}
                  busy={busy}
                />
              )}
              {["Profile", ...(owner ? ["Organization"] : [])].map(
                (section) => (
                  <section key={section} className="card">
                    <h3>{section}</h3>
                    <form
                      onSubmit={form(async (body) => {
                        await api(
                          section === "Profile" ? "/me" : root,
                          section === "Profile" ? "PUT" : "PATCH",
                          body,
                        );
                        reload();
                        setNotice(section + " updated.");
                      })}
                    >
                      <label>
                        {section === "Profile"
                          ? "Display name"
                          : "Organization name"}
                        <input
                          name="name"
                          required
                          maxLength={80}
                          defaultValue={
                            section === "Profile" ? profile.name : org.name
                          }
                        />
                      </label>
                      {section === "Profile" && <p>{profile.email}</p>}
                      <button disabled={busy}>Save changes</button>
                    </form>
                  </section>
                ),
              )}
            </div>
          )}
        </div>
      </section>
      {modal && (
        <Dialog
          title={modal === "loading" ? "Ticket" : title}
          close={close}
          className={modal === "view" ? "case-window" : undefined}
        >
          {feedback}
          {modal === "loading" ? (
            <Skeleton label="Loading ticket" />
          ) : modal === "New ticket" ? (
            <form
              onSubmit={form(async (body) => {
                const created = await api<{ ticket_id: string }>(
                  root + "/tickets",
                  "POST",
                  body,
                );
                setModal("");
                setCustomer("");
                go("Tickets");
                await load();
                setDetail(
                  await api<Detail>(root + "/tickets/" + created.ticket_id),
                );
                setModal("view");
              })}
            >
              <label>
                Customer
                <select
                  value={customer}
                  onChange={(e) => setCustomer(e.target.value)}
                  name={customer ? "customer_id" : undefined}
                >
                  <option value="">New customer</option>
                  {customers.map((c) => (
                    <option value={c.customer_id} key={c.customer_id}>
                      {c.name} · {c.customer_id.slice(0, 6)}
                    </option>
                  ))}
                </select>
              </label>
              {!customer && (
                <label>
                  Customer name
                  <input name="customer" required maxLength={100} />
                </label>
              )}
              <label>
                Complaint
                <textarea name="complaint" required maxLength={8000} rows={5} />
              </label>
              <button disabled={busy} className="primary">
                Create ticket
              </button>
            </form>
          ) : modal === "Invite teammate" ? (
            share ? (
              <div>
                <p>
                  Share this link privately. Only the invited email can use it,
                  once within seven days. Copy it before closing.
                </p>
                <input
                  aria-label="Invitation link"
                  readOnly
                  value={share}
                  onFocus={(e) => e.target.select()}
                />
                <button
                  className="primary"
                  onClick={() =>
                    action(async () => {
                      await navigator.clipboard.writeText(share);
                      setNotice("Link copied.");
                    })
                  }
                >
                  <ClipboardCopy size={16} />
                  Copy link
                </button>
              </div>
            ) : (
              <form
                onSubmit={form(async (body) => {
                  const r = await api<{ token: string }>(
                    root + "/invitations",
                    "POST",
                    body,
                  );
                  setShare(location.origin + "/#invite=" + r.token);
                  await load();
                })}
              >
                <label>
                  Work email
                  <input type="email" name="email" required />
                </label>
                <label>
                  Role
                  <select name="role">
                    <Choices />
                  </select>
                </label>
                <p>Create a private link to send to your teammate.</p>
                <button disabled={busy} className="primary">
                  Create invitation
                </button>
              </form>
            )
          ) : (
            detail && (
              <CaseDesk
                key={detail.ticket_id}
                t={detail}
                manage={manage}
                userId={profile.user_id}
                team={team}
                member={member}
                busy={busy}
                action={action}
                root={root + activeTicket}
                refresh={async () => {
                  const current = await api<Detail>(root + activeTicket);
                  setDetail(current);
                  setTickets((rows) =>
                    rows.map((row) =>
                      row.ticket_id === current.ticket_id
                        ? {
                            ...row,
                            resolution_times: current.events
                              .filter((e) => e.action === "approved")
                              .map((e) => e.created_at),
                            status: current.status,
                            priority: current.priority,
                            department: current.department,
                            assignee: current.assignee,
                            revision: current.revision,
                            resolution: current.resolution,
                            due_at: current.due_at,
                          }
                        : row,
                    ),
                  );
                }}
                open={async (id) =>
                  setDetail(await api<Detail>(root + "/tickets/" + id))
                }
              />
            )
          )}
        </Dialog>
      )}
    </main>
  );
}
