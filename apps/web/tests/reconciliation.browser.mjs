// Run against the production web build and the disposable loopback API in CI.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFile } from "node:fs/promises";

import { dirname, join } from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright-core");
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1280, height: 840 } });
page.setDefaultTimeout(12000);
const button = (name) => page.getByRole("button", { name, exact: true });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
async function checkLayout(width) {
  await page.setViewportSize({ width, height: 840 });
  const overflow = await page.evaluate(() =>
    [
      ...document.querySelectorAll(
        "html, dialog[open], .comparison, .comparison-row, .comparison-source",
      ),
    ]
      .filter((el) => el.scrollWidth > el.clientWidth + 1)
      .map((el) => el.className || el.tagName),
  );
  assert.deepEqual(
    overflow,
    [],
    "Overflow at " + width + "px: " + overflow.join(", "),
  );
}
try {
  const readme = await readFile("../../README.md", "utf8");
  const diagram = readme.split("```mermaid")[1].split("```")[0].trim();
  const docs = await browser.newPage();
  await docs.addScriptTag({
    path: join(dirname(require.resolve("mermaid")), "mermaid.min.js"),
  });
  const svg = await docs.evaluate(async (source) => {
    window.mermaid.initialize({ startOnLoad: false });
    return (await window.mermaid.render("architecture", source)).svg;
  }, diagram);
  assert.ok(svg.includes("Reconciliation engine"));
  await docs.close();
  console.log("PASS: README architecture rendered");
  await page.addInitScript(() => {
    localStorage.setItem(
      "sb-qsfixture-auth-token",
      JSON.stringify({
        access_token: "synthetic-test",
        refresh_token: "fixture",
        expires_at: Math.floor(Date.now() / 1000) + 3600,
        user: { id: "browser-owner", email: "browser@example.test" },
      }),
    );
  });
  await page.goto("http://127.0.0.1:3000");
  await page.getByLabel("Organization name").fill("Browser test");
  await button("Create workspace").click();
  await button("Reconciliation").click();
  await button("Run sample").waitFor();
  await checkLayout(1280);
  await button("Collapse sidebar").click();
  await button("Expand sidebar").click();
  await checkLayout(390);
  await button("Appearance").click();
  await button("Dark").click();
  await button("XL").click();
  await button("Close").click();
  await checkLayout(320);
  await button("Run sample").click();
  await page.getByText("Comparison summary").waitFor();
  await checkLayout(320);
  await page.getByRole("button", { name: /TX-402/ }).click();
  await checkLayout(390);
  await page
    .getByLabel("Review note")
    .fill("Confirm whether the buyer paid twice.");
  await page.getByLabel("Decision").selectOption("ticket");
  await button("Create ticket").click();
  const ticket = page.getByRole("dialog", { name: /^QS-/ });
  await ticket.waitFor();
  await ticket.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByLabel("Review status").selectOption("reviewed");
  await page.getByRole("button", { name: /TX-402.*QS-/ }).waitFor();
  const download = page.waitForEvent("download");
  await button("Export all CSV").click();
  const csv = await readFile(await (await download).path(), "utf8");
  assert.match(csv, /Confirm whether the buyer paid twice/);
  assert.match(csv, /TX-408/);
  await button("Appearance").click();
  await button("Light").click();
  await button("XS").click();
  await button("Close").click();
  await checkLayout(1024);
  await button("New comparison").click();
  await page.getByLabel("Report name").fill("Two files");
  for (const name of ["orders", "payments"]) {
    await page
      .locator('input[name="' + name + '"]')
      .setInputFiles("public/reconcile-" + name + ".csv");
  }
  await button("Compare files").click();
  await page.getByText(/No charges checked for settlement/).waitFor();
  await checkLayout(1280);
  const history = page.getByLabel("Report history");
  const sample = history.locator("option").filter({ hasText: "Sample comparison" });
  await history.selectOption({ label: await sample.innerText() });
  await page.getByLabel("Search records").fill("TX-408");
  await page.getByRole("button", { name: /TX-408/ }).click();
  await page.getByText(/Possible orders .*ORD-107, ORD-108/).waitFor();
  await page.getByLabel("Review note").fill("Customer confirmed the second invoice.");
  await button("Save review").click();
  await page.getByLabel("Review status").selectOption("reviewed");
  await page.getByRole("button", { name: /TX-408.*Reviewed/ }).click();
  await page.getByText("Customer confirmed the second invoice.").waitFor();
  await button("Close").click();
  await button("Tickets").click();
  await checkLayout(390);
  await button("Open sidebar").click();
  await button("Reconciliation").click();
  await page.getByText("Comparison summary").waitFor();
  await checkLayout(390);
  assert.deepEqual(errors, []);
  console.log(
    "PASS: comparison, review, ticket, export, two-file upload, theme and responsive layouts",
  );
} catch (error) {
  console.error((await page.locator("body").innerText()).slice(0, 1100));
  throw error;
} finally {
  await browser.close();
}
