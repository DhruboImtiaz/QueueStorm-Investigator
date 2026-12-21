"use client";
import Skeleton from "./skeleton";
import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, CheckCircle2, LogOut, ShieldCheck } from "lucide-react";
import { api, ApiError, supabase, type Profile, type Org } from "./api";
import Workspace from "./workspace";
import Portal from "./portal";

import Appearance from "./appearance";
import Brand from "./brand";
function Art() {
  return (
    <svg
      className="waves"
      viewBox="0 0 720 340"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      {Array.from({ length: 30 }, (_, i) => (
        <path
          key={i}
          d={
            "M-10 " +
            (240 + i * 4) +
            " C140 " +
            (232 - i * 4) +
            " 222 " +
            (5 + i * 11) +
            " 363 " +
            (135 + i * 5) +
            " S573 " +
            (260 - i * 8) +
            " 740 " +
            (18 + i * 10)
          }
          fill="none"
          stroke={i === 8 ? "#edff89" : "#8ea8ff"}
          strokeWidth={i === 8 ? 2 : 1.2}
          opacity={i === 8 ? 1 : 0.22 + i * 0.015}
        />
      ))}
    </svg>
  );
}

export default function Home() {
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [signup, setSignup] = useState(false),
    [pending, setPending] = useState(""),
    [message, setMessage] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [profile, setProfile] = useState<Profile | null>(null),
    [active, setActive] = useState(""),
    [creating, setCreating] = useState(false);
  const [portal, setPortal] = useState(false);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    function readInvitation() {
      const token = new URLSearchParams(location.hash.slice(1)).get("invite");
      if (token && /^[\w-]{40,80}$/.test(token)) {
        sessionStorage.setItem("qs-invitation", token);
        history.replaceState(null, "", location.pathname);
      }
      setPending(sessionStorage.getItem("qs-invitation") || "");
    }
    readInvitation();
    window.addEventListener("hashchange", readInvitation);
    return () => window.removeEventListener("hashchange", readInvitation);
  }, []);
  useEffect(() => {
    if (!supabase) {
      setUserId(null);
      return;
    }
    const { data } = supabase.auth.onAuthStateChange((event, session) => {
      setUserId(session?.user.id || null);
      if (event === "SIGNED_OUT") {
        setProfile(null);
        setPortal(false);
        setActive("");
        setMessage("");
        setError("");
        setCreating(false);
      }
    });
    return () => data.subscription.unsubscribe();
  }, []);
  useEffect(() => {
    if (!userId) return;
    let valid = true;
    api<Profile>("/me")
      .then((p) => {
        if (valid && p.user_id === userId) {
          setProfile(p);
          setError("");
          setActive((previous) =>
            p.organizations.some((o) => o.org_id === previous)
              ? previous
              : p.organizations[0]?.org_id || "",
          );
        }
      })
      .catch((e) => {
        if (valid) {
          if (e instanceof ApiError && [401, 403].includes(e.status))
            setProfile(null);
          setError(e.message);
        }
      });
    return () => {
      valid = false;
    };
  }, [userId, refresh]);
  // Membership can change while this browser is open in another workspace.
  useEffect(() => {
    if (!userId || !profile?.organizations.length || pending || creating)
      return;
    function recheck() {
      if (document.visibilityState === "visible")
        setRefresh((value) => value + 1);
    }
    const timer = window.setInterval(recheck, 30_000);
    window.addEventListener("focus", recheck);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", recheck);
    };
  }, [userId, profile?.organizations.length, pending, creating]);
  const current =
    profile?.user_id === userId
      ? profile?.organizations.find((o) => o.org_id === active) ||
        profile?.organizations[0]
      : undefined;
  function forget() {
    sessionStorage.removeItem("qs-invitation");
    setPending("");
    setError("");
  }
  async function signOut() {
    await supabase?.auth.signOut({ scope: "local" });
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    const fields = new FormData(e.currentTarget);
    try {
      if (!supabase)
        throw Error(
          "Configure the Supabase URL and publishable key in apps/web/.env.local.",
        );
      if (!userId) {
        const credentials = {
          email: String(fields.get("email")).trim(),
          password: String(fields.get("password")),
        };
        const result = signup
          ? await supabase.auth.signUp(credentials)
          : await supabase.auth.signInWithPassword(credentials);
        if (result.error) throw result.error;
        if (!result.data.session)
          setMessage(
            "Check your email to confirm your account, then sign in here.",
          );
      } else {
        const org = await api<Org>(
          pending ? "/invitations/accept" : "/organizations",
          "POST",
          pending ? { token: pending } : { name: fields.get("name") },
        );
        if (pending) forget();
        setActive(org.org_id);
        setCreating(false);
        setProfile(null);
        setRefresh((x) => x + 1);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }
  if (
    userId === undefined ||
    (userId && (!profile || profile.user_id !== userId) && !error)
  )
    return (
      <main className="loading">
        <div className="card">
          <Skeleton label="Opening QueueStorm" rows={2} />
        </div>
      </main>
    );
  if (userId && profile?.user_id === userId && portal && !pending)
    return (
      <Portal
        key={userId}
        back={() => {
          setPortal(false);
          setRefresh((x) => x + 1);
        }}
        logout={signOut}
      />
    );
  if (
    userId &&
    profile?.user_id === userId &&
    current &&
    !pending &&
    !creating
  ) {
    return (
      <Workspace
        key={current.org_id + userId + current.role}
        org={current}
        profile={profile}
        select={setActive}
        reload={() => setRefresh((x) => x + 1)}
        create={() => setCreating(true)}
        portal={() => setPortal(true)}
        logout={signOut}
      />
    );
  }
  return (
    <main className="entry">
      <section className="story">
        <div className="story-top">
          <Brand />
          <Appearance />
        </div>
        <div>
          <div className="eyebrow">
            <i /> Payment operations
          </div>
          <h1>
            From complaint
            <br />
            to <em>clarity.</em>
          </h1>
          <p>
            Trace a payment, check the evidence and review the resolution with
            your team.
          </p>
        </div>
        <Art />
        <small>
          <ShieldCheck size={17} /> Private workspaces for support teams
        </small>
      </section>
      <section className="access">
        <div className="panel">
          <div className="eyebrow">
            {pending
              ? "Team invitation"
              : userId
                ? "Workspace setup"
                : signup
                  ? "Get started"
                  : "Member access"}
          </div>
          <h2>
            {userId
              ? pending
                ? "Join your team"
                : "Create a workspace"
              : signup
                ? "Create an account"
                : "Welcome back"}
          </h2>
          <p>
            {userId
              ? profile?.user_id === userId
                ? profile.email
                : null
              : pending
                ? "Use the email address your teammate invited."
                : signup
                  ? "Create your account, then set up or join a workspace."
                  : "Sign in to your workspace or customer portal."}
          </p>
          {userId && !pending && profile && (
            <button className="wide" onClick={() => setPortal(true)}>
              Open customer portal
            </button>
          )}
          {error && (
            <div className="alert" role="alert">
              {error}
            </div>
          )}
          {message && (
            <p role="status">
              <CheckCircle2 size={17} /> {message}
            </p>
          )}
          {userId && profile?.user_id !== userId ? (
            <button
              onClick={() => {
                setError("");
                setRefresh((x) => x + 1);
              }}
            >
              Retry
            </button>
          ) : (
            <form onSubmit={submit}>
              {!userId ? (
                <>
                  <label>
                    Email address
                    <input
                      name="email"
                      type="email"
                      autoComplete="email"
                      placeholder="you@company.com"
                      required
                    />
                  </label>
                  <label>
                    Password
                    <input
                      name="password"
                      type="password"
                      minLength={signup ? 8 : 1}
                      autoComplete={
                        signup ? "new-password" : "current-password"
                      }
                      placeholder={
                        signup ? "At least 8 characters" : "Your password"
                      }
                      required
                    />
                  </label>
                </>
              ) : !pending ? (
                <label>
                  Organization name
                  <input
                    name="name"
                    required
                    maxLength={80}
                    placeholder="Your business name"
                  />
                </label>
              ) : null}
              <button className="primary wide" disabled={busy}>
                {busy
                  ? "Please wait…"
                  : userId
                    ? pending
                      ? "Accept invitation"
                      : "Create workspace"
                    : signup
                      ? "Create account"
                      : "Sign in"}
                <ArrowRight size={18} />
              </button>
            </form>
          )}
          {!userId ? (
            <p className="switch">
              {signup ? "Already registered?" : "New to QueueStorm?"}{" "}
              <button
                className="link"
                onClick={() => {
                  setSignup(!signup);
                  setError("");
                  setMessage("");
                }}
              >
                {signup ? "Sign in" : "Create account"}
              </button>
            </p>
          ) : (
            <div className="row">
              {pending ? (
                <button className="link" onClick={forget}>
                  Dismiss invitation
                </button>
              ) : current ? (
                <button className="link" onClick={() => setCreating(false)}>
                  Cancel
                </button>
              ) : null}
              <button className="link" onClick={signOut}>
                <LogOut size={16} /> Sign out
              </button>
            </div>
          )}
        </div>
      </section>
    </main>
  );
}
