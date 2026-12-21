import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  const p = await browser.newPage({ viewport: { width: 1340, height: 850 } });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(7000);
  await p.goto(process.env.STUDIO_URL || "http://127.0.0.1:5182/", {
    waitUntil: "networkidle",
  });
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  assert.ok(
    await p.locator(".stage img").evaluate((img) => img.naturalWidth > 0),
  );
  await p.screenshot({ path: "/tmp/atelier-desktop.png" });
  await p.pdf({
    path: "/tmp/atelier-proof.pdf",
    preferCSSPageSize: true,
    printBackground: true,
  });
  await click("Next spread");
  await click("Cinema");
  await click("Modern");
  if (!process.env.OFFLINE) {
    await click("Inspiration");
    await p.locator("article").first().waitFor();
    assert.equal(await p.locator("article").count(), 20);
    await p.locator("article button").first().click();
    await click("Close");
  }
  await click("Insights");
  await p.keyboard.press("Escape");
  await click("Start blank");
  await p.getByLabel("Title").fill("The coast");
  await p.getByLabel("Story").fill("A morning walk.\n\nAn evening swim.");
  await p.locator("input[type=file]").setInputFiles("public/sample/rocket.jpg");
  await p.getByLabel("Remove rocket.jpg").waitFor();
  assert.equal(await p.locator(".film button").count(), 2);
  await p.setViewportSize({ width: 390, height: 844 });
  await p.screenshot({ path: "/tmp/atelier-mobile.png", fullPage: true });
  assert.equal(
    await p.evaluate(() => document.documentElement.scrollWidth),
    390,
  );
  assert.deepEqual(errors, []);
  console.log("Studio smoke test passed");
} finally {
  await browser.close();
}
