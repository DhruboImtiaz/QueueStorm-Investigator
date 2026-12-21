import { useEffect, useState } from "react";
import { BookmarkPlus, Search, X } from "lucide-react";
import { states } from "./api";
import Dialog from "./dialog";
import { blank, readViews, type Filter, type View } from "./filters";

export default function QueueFilters({
  scope,
  filter,
  change,
}: {
  scope: string;
  filter: Filter;
  change: (next: Filter) => void;
}) {
  const [views, setViews] = useState<View[]>([]);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const key = "qs-views:" + scope;
  useEffect(() => {
    try {
      setViews(readViews(localStorage.getItem(key), Object.keys(states)));
    } catch {
      setError("Browser storage is unavailable.");
    }
  }, [key]);

  function store(next: View[]) {
    try {
      localStorage.setItem(key, JSON.stringify(next));
      setViews(next);
      setSaving(false);
      setError("");
    } catch {
      setError("Could not save these filters in your browser.");
    }
  }
  const applied = !!(filter.query.trim() || filter.status || filter.priority);
  return (
    <div className="queue-filters">
      <div className="tools">
        <label className="search">
          <Search size={16} />
          <input
            aria-label="Search tickets"
            placeholder="Search tickets"
            value={filter.query}
            maxLength={200}
            onChange={(e) => change({ ...filter, query: e.target.value })}
          />
        </label>
        <select
          aria-label="Filter by status"
          value={filter.status}
          onChange={(e) => change({ ...filter, status: e.target.value })}
        >
          <option value="">All statuses</option>
          {Object.entries(states).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by priority"
          value={filter.priority}
          onChange={(e) => change({ ...filter, priority: e.target.value })}
        >
          <option value="">All priorities</option>
          {["Critical", "High", "Medium", "Low"].map((v) => (
            <option key={v} value={v.toLowerCase()}>
              {v}
            </option>
          ))}
        </select>
        <button
          disabled={!applied}
          onClick={() => {
            setSaving(true);
            setError("");
            setName("");
          }}
        >
          <BookmarkPlus size={16} />
          Save filter
        </button>
      </div>
      {(views.length > 0 || applied) && (
        <div className="saved-views">
          {views.map((v) => (
            <div key={v.name}>
              <button
                aria-pressed={
                  filter.status === v.status &&
                  filter.query === v.query &&
                  filter.priority === v.priority
                }
                onClick={() =>
                  change({
                    status: v.status,
                    priority: v.priority,
                    query: v.query,
                  })
                }
              >
                {v.name}
              </button>
              <button
                aria-label={"Delete filter " + v.name}
                title="Delete filter"
                onClick={() => {
                  if (window.confirm("Delete saved filter “" + v.name + "”?"))
                    store(views.filter((other) => other !== v));
                }}
              >
                <X size={14} />
              </button>
            </div>
          ))}
          {applied && (
            <button className="link" onClick={() => change(blank)}>
              Clear filters
            </button>
          )}
        </div>
      )}
      {!saving && error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {saving && (
        <Dialog
          title="Save filter"
          close={() => {
            setSaving(false);
            setError("");
          }}
        >
          <p>
            The name, search text, status and priority will be saved in this
            browser for your account and workspace.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (
                views.some(
                  (v) => v.name.toLowerCase() === name.trim().toLowerCase(),
                )
              ) {
                setError("Choose a different filter name.");
                return;
              }
              store([...views, { ...filter, name: name.trim() }]);
            }}
          >
            <label>
              Filter name
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={40}
                placeholder="High priority refunds"
              />
            </label>
            {error && (
              <div role="alert" className="alert">
                {error}
              </div>
            )}
            <button className="primary" disabled={!name.trim()}>
              Save filter
            </button>
          </form>
        </Dialog>
      )}
    </div>
  );
}
