import assert from "node:assert/strict";
import test from "node:test";
import { encodeEvidence } from "../app/evidence-file.ts";

test("normalizes receipt names and preserves binary bytes at the upload limit", async () => {
  const bytes = Uint8Array.from({ length: 512 * 1024 }, (_, i) => i % 256);
  const file = new File([bytes], "receipt #1.PNG");
  const result = await encodeEvidence(file);
  assert.equal(result.file_name, "receipt _1.png");
  assert.deepEqual(Buffer.from(result.content, "base64"), Buffer.from(bytes));
});

test("rejects empty, oversized and unsupported files before upload", async () => {
  for (const file of [
    new File([], "empty.txt"),
    new File([new Uint8Array(524289)], "large.pdf"),
    new File(["abc"], "note.html"),
  ])
    await assert.rejects(encodeEvidence(file), /Choose/);
});
