import { chromium } from "playwright";
import assert from "node:assert/strict";
const base = "http://127.0.0.1:5187";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 930 },
  });
  page.setDefaultTimeout(9000);
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  await page.goto(base, { waitUntil: "networkidle" });
  assert.equal((await page.request.get(base + "/fixture-only")).status(), 204);
  await click("Storyboard");
  await click("Design book");
  await page
    .getByText("Keep this sequence.")
    .waitFor({ state: "attached", timeout: 60000 });
  // Inspect the request without invoking the PDF worker on fixture data.
  let draft;
  await page.route("**/api/pdf", async (route) => {
    draft = route.request().postDataJSON();
    await route.fulfill({ contentType: "application/pdf", body: "%PDF-test" });
  });
  const downloaded = page.waitForEvent("download");
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Download PDF" })
    .click();
  await downloaded;
  assert.equal(draft.pages.length, 3);
  assert.ok(draft.pages.every((p) => p.scene?.layers.length));
  await page.unroute("**/api/pdf");
  await click("Use this book");
  await page.locator(".activePlan").waitFor();
  const version = (await page.locator(".saveRow small").innerText()).split(
    " · ",
  )[1];
  await page.reload({ waitUntil: "networkidle" });
  await click("Books");
  await page.getByText("Orbit · " + version, { exact: true }).click();
  await page.locator(".activePlan").waitFor();
  await click("Storyboard");
  assert.equal(await page.locator(".boardImage").count(), 3);
  await click("Inspect spread 2");
  await click("Next proof");
  await page.getByText("Edit spread →").click();
  await page
    .locator(".stage")
    .getByText("look back in time", { exact: true })
    .waitFor();
  assert.equal(await page.locator(".print .scene").count(), 3);
  await page.locator("aside textarea").fill("Changed material");
  assert.equal(await page.locator(".activePlan").count(), 0);
  console.log("Storyboard preview, selection, restore and edit passed");
} finally {
  await browser.close();
}
