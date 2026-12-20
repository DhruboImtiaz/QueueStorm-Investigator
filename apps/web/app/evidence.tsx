import { encodeEvidence } from "./evidence-file";
import { api } from "./api";

export type Action = (fn: () => Promise<void>) => Promise<void>;
export function Upload({
  root,
  action,
  busy,
  refresh,
}: {
  root: string;
  action: Action;
  busy: boolean;
  refresh: () => Promise<void>;
}) {
  return (
    <form
      className="case-form"
      onSubmit={(e) => {
        e.preventDefault();
        const form = e.currentTarget;
        const file = new FormData(form).get("evidence");
        if (!(file instanceof File) || !file.name) return;
        void action(async () => {
          await api(root + "/files", "POST", await encodeEvidence(file));
          form.reset();
          await refresh();
        });
      }}
    >
      <label>
        Supporting document
        <input
          required
          type="file"
          name="evidence"
          accept=".png,.jpg,.jpeg,.pdf,.txt"
        />
      </label>
      <small>
        PDF, PNG, JPG or text · 512 KiB max. Use synthetic files without
        personal or card details.
      </small>
      <button disabled={busy}>Attach evidence</button>
    </form>
  );
}
export async function download(root: string, slot: number) {
  const file = await api<{ file_name: string; content: string }>(
    root + "/files/" + slot,
  );
  const data = Uint8Array.from(atob(file.content), (x) => x.charCodeAt(0));
  const href = URL.createObjectURL(
    new Blob([data], { type: "application/octet-stream" }),
  );
  const a = document.createElement("a");
  a.href = href;
  a.download = file.file_name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}
