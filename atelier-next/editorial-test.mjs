import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  const p = await browser.newPage({ viewport: { width: 1450, height: 1030 } });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(8000);
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  const base = "http://127.0.0.1:5187";
  await p.goto(base, { waitUntil: "networkidle" });
  assert.equal((await p.request.get(base + "/fixture-only")).status(), 204);
  await p.locator("aside textarea").fill("A night above the earth.");
  await p.getByText("Manual layouts", { exact: true }).click();
  await click("Explore");
  assert.equal(await p.locator(".writing select").inputValue(), "create");
  await click("Generate directions");
  await p.locator(".draft summary").click();
  await p.getByText("YOUR NOTES", { exact: true }).waitFor();
  await p.locator(".judge summary").click();
  await click("Compare proofs");
  await p.locator(".recommend").waitFor({ timeout: 90000 });
  assert.match(await p.locator(".recommend").innerText(), /Night Suit/);
  await p.goto(new URL("examples/atelier.html", import.meta.url).href, {
    waitUntil: "networkidle",
  });
  await click("Books");
  await p.getByText("Ten words to a book", { exact: false }).click();
  await p.setViewportSize({ width: 390, height: 844 });
  assert.equal(
    await p.locator("dialog").evaluate((d) => d.scrollWidth - d.clientWidth),
    0,
  );
  await click("Choose Night Suit");
  await click("Preview book");
  await p.locator(".editCopy summary").first().click();
  await p
    .getByLabel("Passage", { exact: true })
    .first()
    .fill("We counted down in the dark.");
  await click("Use this book");
  await p.locator(".activePlan").waitFor();
  assert.match(await p.locator(".stage").innerText(), /counted down/);
  assert.match(await p.locator("aside textarea").inputValue(), /Launch night/);
  assert.deepEqual(errors, []);
  console.log(
    "Sparse draft, blind visual selection, offline mobile copy edits and original notes passed",
  );
} finally {
  await browser.close();
}
