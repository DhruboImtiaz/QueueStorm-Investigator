import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { readCsvFile } from "../app/csv-file.ts";

test("reads the downloadable template and UTF-8 exports with a BOM", async () => {
  const sample = await readFile(
    new URL("../public/sample-payments.csv", import.meta.url),
    "utf8",
  );
  const content = sample.replace("Demo Cafe", "ঢাকা ক্যাফে");
  const file = new File(["\uFEFF", content], "payments.csv");
  assert.equal(await readCsvFile(file), content);
});

test("rejects corrupted text instead of replacing payment data", async () => {
  const file = new File([new Uint8Array([0xc3, 0x28])], "broken.csv");
  await assert.rejects(readCsvFile(file), /UTF-8/);
});

test("enforces the 1 MiB limit in bytes", async () => {
  const full = new File(["x".repeat(1024 * 1024)], "full.csv");
  assert.equal((await readCsvFile(full)).length, full.size);
  await assert.rejects(
    readCsvFile(new File([full, "x"], "large.csv")),
    /1 MiB/,
  );
});
