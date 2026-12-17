"use client";
import { useState, type FormEvent } from "react";
import { FileUp, History } from "lucide-react";
import { api, type Customer } from "./api";

type Mapping = Record<string, string>;
type Upload = {
  file_name: string;
  content: string;
  headers: string[];
  required: string[];
  optional: string[];
  mapping: Mapping;
};
type Preview = {
  preview_id: string;
  customer: string;
  added: number;
  skipped: number;
  duplicate_lines: number[];
  errors: { line: number; message: string }[];
  sample: {
    transaction_id: string;
    payment_reference: string;
    amount: string;
    counterparty: string;
    status: string;
    occurred_at: string;
  }[];
};
type Saved = { customer_id: string; added: number; skipped: number };
type HistoryPage = {
  items: (Saved & {
    import_id: string;
    customer: string;
    imported_by: string;
    created_at: number;
    file_name: string;
  })[];
  has_more: boolean;
};
type Props = {
  root: string;
  customers: Customer[];
  busy: boolean;
  action: (fn: () => Promise<void>) => Promise<void>;
  onSaved: (cid: string) => Promise<void>;
};

function Report({ result }: { result: Preview }) {
  const issues = [
    ...result.errors,
    ...result.duplicate_lines.map((line) => ({
      line,
      message: "Duplicate payment skipped",
    })),
  ].sort((a, b) => a.line - b.line);
  function download() {
    const text = issues
      .map((item) => "Line " + item.line + " · " + item.message)
      .join("\n");
    const url = URL.createObjectURL(
      new Blob([text], { type: "text/plain;charset=utf-8" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = "payment-import-report.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <div className="csv-report" aria-live="polite">
      <h3>Review payments for {result.customer}</h3>
      <p>
        {result.added} new · {result.skipped} duplicates ·{" "}
        {result.errors.length} invalid
      </p>
      {issues.length > 0 && (
        <div className={result.errors.length ? "alert" : "csv-note"}>
          <b>
            {result.errors.length
              ? "Fix invalid rows and upload the corrected file."
              : "Exact duplicates will be skipped."}
          </b>
          {issues.slice(0, 4).map((item) => (
            <div key={item.line}>
              Line {item.line} · {item.message}
            </div>
          ))}
          <button type="button" className="link" onClick={download}>
            Download full report
          </button>
        </div>
      )}
      {result.sample.length > 0 && (
        <>
          <small>
            Showing {result.sample.length} of {result.added} new payments
          </small>
          <div className="csv-scroll">
            <table>
              <thead>
                <tr>
                  <th>Transaction</th>
                  <th>Merchant</th>
                  <th>Status</th>
                  <th>BDT</th>
                </tr>
              </thead>
              <tbody>
                {result.sample.map((p) => (
                  <tr key={p.transaction_id}>
                    <td>
                      {p.transaction_id}
                      <small>{p.payment_reference}</small>
                    </td>
                    <td>
                      {p.counterparty}
                      <small>{p.occurred_at}</small>
                    </td>
                    <td>{p.status}</td>
                    <td>{p.amount}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

export default function Imports({ root, customers, busy, action, onSaved }: Props) {
  const [mode, setMode] = useState<"upload" | "history" | null>(null);
  const [file, setFile] = useState<Upload | null>(null);
  const [mapping, setMapping] = useState<Mapping>({});
  const [cid, setCid] = useState("");
  const [name, setName] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [history, setHistory] = useState<HistoryPage | null>(null);
  const [offset, setOffset] = useState(0);
  const [notice, setNotice] = useState("");
  const path = root + "/imports";

  function reset() {
    setFile(null);
    setPreview(null);
    setMapping({});
    setNotice("");
    setName("");
    setCid("");
  }

  function historyPage(start: number) {
    void action(async () => {
      const page = await api<HistoryPage>(path + "?offset=" + start);
      setHistory(page);
      setOffset(start);
      setMode("history");
    });
  }

  function read(input?: File) {
    setFile(null);
    setPreview(null);
    setNotice("");
    void action(async () => {
      if (input && input.size > 1024 * 1024)
        throw Error("Choose a CSV up to 1 MiB.");
      let content: string;
      if (input) {
        try {
          content = new TextDecoder("utf-8", { fatal: true }).decode(
            await input.arrayBuffer(),
          );
        } catch {
          throw Error("Save the file as UTF-8 CSV and try again.");
        }
      } else {
        const sample = await fetch("/sample-payments.csv");
        if (!sample.ok) throw Error("Could not load the sample CSV.");
        content = await sample.text();
        setCid("");
        setName("Sample customer");
      }
      const columns = await api<Omit<Upload, "file_name" | "content">>(
        path + "/columns", "POST", { content },
      );
      setFile({ ...columns, content, file_name: input?.name || "sample-payments.csv" });
      setMapping(columns.mapping);
    });
  }

  function payload(upload: Upload) {
    return {
      file_name: upload.file_name,
      content: upload.content,
      mapping,
      ...(cid ? { customer_id: cid } : { new_customer: name.trim() }),
    };
  }

  function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || busy || preview) return;
    void action(async () => {
      setPreview(await api<Preview>(path + "/preview", "POST", payload(file)));
    });
  }

  function save() {
    if (!file || busy || !preview || preview.errors.length || !preview.added) return;
    void action(async () => {
      setPreview(null);
      const saved = await api<Saved>(path, "POST", {
        ...payload(file),
        preview_id: preview.preview_id,
      });
      reset();
      setMode(null);
      setNotice("Imported " + saved.added + " for " + preview.customer +
        " · " + saved.skipped + " duplicates skipped.");
      await onSaved(saved.customer_id);
    });
  }

  return (
    <section className="card csv">
      <div className="row">
        <div>
          <h3>Payment imports</h3>
          <small>Upload one customer’s CSV and review it before saving.</small>
        </div>
        <div className="csv-buttons">
          <button
            disabled={busy}
            aria-expanded={mode === "history"}
            onClick={() => mode === "history" ? setMode(null) : historyPage(0)}
          >
            <History size={16} />
            {mode === "history" ? "Close history" : "History"}
          </button>
          <button
            className={mode === "upload" ? "" : "primary"}
            disabled={busy}
            aria-expanded={mode === "upload"}
            onClick={() => {
              if (mode === "upload") {
                reset();
                setMode(null);
              } else setMode("upload");
            }}
          >
            <FileUp size={16} />
            {mode === "upload" ? "Cancel" : "Import CSV"}
          </button>
        </div>
      </div>
      {notice && <p role="status">{notice}</p>}
      {mode === "history" && history && (
        <div className="csv-history">
          {!history.items.length && <p>No completed imports yet.</p>}
          {history.items.map((item) => (
            <div className="row" key={item.import_id}>
              <div>
                <b>{item.file_name}</b>
                <small>
                  {item.customer} · {item.imported_by} · {new Date(item.created_at * 1000).toLocaleString()}
                </small>
              </div>
              <span>{item.added} imported · {item.skipped} skipped</span>
            </div>
          ))}
          {(offset > 0 || history.has_more) && (
            <div className="row">
              <button disabled={busy || !offset} onClick={() => historyPage(offset - 10)}>Previous</button>
              <button disabled={busy || !history.has_more} onClick={() => historyPage(offset + 10)}>Next</button>
            </div>
          )}
        </div>
      )}
      {mode === "upload" && (
        <form onSubmit={review}>
          <fieldset disabled={busy}>
            <div className="csv-note">
              <b>Use synthetic BDT payments only.</b> Up to 1,000 rows and 1 MiB per file.
              Imported payments require human review.
              <div className="csv-buttons">
                <button type="button" className="link" onClick={() => read()}>Use sample CSV</button>
                <a href="/sample-payments.csv" download>Download template</a>
              </div>
            </div>
            <label>
              UTF-8 CSV
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={(event) => {
                  const f = event.target.files?.[0];
                  event.target.value = "";
                  if (f) read(f);
                }}
              />
            </label>
            {file && (
              <>
                <b>{file.file_name}</b>
                <div className="csv-grid">
                  <label>
                    Customer
                    <select value={cid} onChange={(event) => {
                      setCid(event.target.value);
                      setPreview(null);
                    }}>
                      <option value="">Create a customer</option>
                      {customers.filter((c) => c.can_import).map((c) => (
                        <option key={c.customer_id} value={c.customer_id}>
                          {c.name} · {c.customer_id.slice(0, 8)}
                        </option>
                      ))}
                    </select>
                  </label>
                  {!cid && (
                    <label>
                      New customer name
                      <input required maxLength={100} value={name} onChange={(event) => {
                        setName(event.target.value);
                        setPreview(null);
                      }} />
                    </label>
                  )}
                </div>
                <small>Only customers without linked accounts or simulated payments can receive imports.</small>
                <details open={!file.required.every((f) => mapping[f])}>
                  <summary>
                    Match CSV columns · {file.required.filter((f) => mapping[f]).length} of {file.required.length} required
                  </summary>
                  <div className="csv-grid">
                    {[...file.required, ...file.optional].map((field) => (
                      <label key={field}>
                        {field.replaceAll("_", " ")}{file.required.includes(field) ? " *" : ""}
                        <select value={mapping[field] || ""} onChange={(event) => {
                          const next = { ...mapping };
                          if (event.target.value) next[field] = event.target.value;
                          else delete next[field];
                          setMapping(next);
                          setPreview(null);
                        }}>
                          <option value="">{file.required.includes(field) ? "Choose column" : "Skip"}</option>
                          {file.headers.filter((h) => h.toLowerCase() !== "customer_id").map((h) => (
                            <option key={h} value={h}>{h}</option>
                          ))}
                        </select>
                      </label>
                    ))}
                  </div>
                </details>
                {preview && <Report result={preview} />}
                <div className="csv-buttons">
                  {preview ? (
                    <>
                      <button type="button" onClick={() => setPreview(null)}>Back to setup</button>
                      {!preview.errors.length && preview.added > 0 && (
                        <button type="button" className="primary" onClick={save}>
                          Import {preview.added} {preview.added === 1 ? "payment" : "payments"}
                        </button>
                      )}
                    </>
                  ) : (
                    <button className="primary" disabled={!file.required.every((f) => mapping[f]) || (!cid && !name.trim())}>
                      {busy ? "Working…" : "Preview payments"}
                    </button>
                  )}
                </div>
              </>
            )}
          </fieldset>
        </form>
      )}
    </section>
  );
}
