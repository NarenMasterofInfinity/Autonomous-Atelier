// Only run with the temporary provider stub started by test-local.sh.
import { chromium } from "playwright";
import assert from "node:assert/strict";
const base = "http://127.0.0.1:5187";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 940 } });
  p.setDefaultTimeout(8000);
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  await p.goto(base, { waitUntil: "networkidle" });
  assert.equal(
    (await (await p.request.get(base + "/api/status")).json()).model,
    "gpt-6.1-terra",
  );
  assert.equal((await p.request.get(base + "/fixture-only")).status(), 204);
  await click("Compare designs");
  await p.getByText(/Cost & recovery/).click();
  await p.getByLabel(/Allow one paid/).check();
  const started = p.waitForResponse(
    (r) => r.url().includes("/api/runs/") && r.request().method() === "POST",
  );
  await click("Generate pair");
  assert.equal((await started).status(), 202);
  await p.reload({ waitUntil: "networkidle" });
  await click("Books");
  await p
    .getByText(/Orbit · v/)
    .first()
    .click();
  await click("Use Midnight");
  await p.getByText(/Saved · v2/).waitFor();
  await p.reload({ waitUntil: "networkidle" });
  await click("Books");
  await p
    .getByText(/Orbit · v2/)
    .first()
    .click();
  await p
    .locator(".stage [data-kind=label]")
    .getByText("Midnight")
    .or(p.locator(".stage [data-kind=label]").filter({ hasText: "Midnight" }))
    .first()
    .waitFor();
  await p.pdf({
    path: "/tmp/atelier-selected.pdf",
    printBackground: true,
    preferCSSPageSize: true,
  });
  await click("Insights");
  await p.getByText(/Spread 1 · gpt-6.2-sol/).click();
  await p.getByText(/0.0195 for this pair/).waitFor();
  console.log("Recovered generation and selected Sol design");
} finally {
  await browser.close();
}
