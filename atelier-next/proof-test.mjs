import { chromium } from "playwright";
import assert from "node:assert/strict";
const base = "http://127.0.0.1:5187";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  p.setDefaultTimeout(20000);
  p.on("pageerror", console.error);
  assert.equal((await p.request.get(base + "/fixture-only")).status(), 204);
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  await p.goto(base, { waitUntil: "networkidle" });
  await click("Compare designs");
  await p.screenshot({ path: "/tmp/new-comparison.png" });
  await click("Check Flight path");
  const done = async () => {
    await p.waitForFunction(
      () =>
        document.querySelector(".proofReport") ||
        document.querySelector("[role=alert]"),
    );
    const error = await p.locator("[role=alert]").allTextContents();
    assert.deepEqual(error, []);
  };
  await done();
  await p.screenshot({ path: "/tmp/local-proof.png" });
  await click("Use Flight path · Proof");
  await p.locator(".stage .scene svg").first().waitFor();
  await p.screenshot({ path: "/tmp/new-studio.png" });
  await p.pdf({
    path: "/tmp/flight.pdf",
    preferCSSPageSize: true,
    printBackground: true,
  });
  await click("Compare designs");
  await click("Inspect Flight path");
  await click("Critique & refine");
  await p.getByText("Visual critique", { exact: true }).waitFor();
  await click("Use Revised orbit");
  await p.locator(".stage .scene svg").first().waitFor();
  console.log(
    "Verified local revision, full-resolution proof input, simulated critique and selection",
  );
} finally {
  await browser.close();
}
