import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  for (const offline of [false, true]) {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 910 },
    });
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("request", (r) => {
      if (!/^(file:|data:|blob:|http:\/\/127.0.0.1:)/.test(r.url()))
        errors.push("External request");
    });
    const click = (name) =>
      page.getByRole("button", { name, exact: true }).click();
    await page.goto(
      offline
        ? new URL("examples/atelier.html", import.meta.url).href
        : "http://127.0.0.1:5182",
      { waitUntil: "networkidle" },
    );
    await click("Compare designs");
    await page.screenshot({ path: "/tmp/atelier-compare.png" });
    await click("Use Field notes");
    await click("Save version");
    await page.getByText(/^Saved · v/).waitFor();
    await page.reload({ waitUntil: "networkidle" });
    await click("Books");
    await page
      .getByText(/^Orbit · v/)
      .first()
      .click();
    await page.locator(".stage .scene").waitFor();
    assert.equal(await page.locator(".print .scene").count(), offline ? 3 : 1);
    await page.screenshot({ path: "/tmp/atelier-choose.png" });
    if (!offline) {
      await click("Books");
      await page.getByText("Wonderla", { exact: false }).first().click();
      await page.locator(".photos img").nth(4).waitFor();
      await page.waitForLoadState("networkidle");
      await page.evaluate(() => document.fonts.ready);
      assert.equal(await page.locator(".film button").count(), 3);
      await page.pdf({
        path: "/tmp/atelier-wonderla.pdf",
        printBackground: true,
        preferCSSPageSize: true,
      });
      await click("Compare designs");
      await click("Use Offset");
      await page.waitForLoadState("networkidle");
      await page.pdf({
        path: "/tmp/wonderla-next.pdf",
        printBackground: true,
        preferCSSPageSize: true,
      });
    }
    await page.setViewportSize({ width: 375, height: 800 });
    await click("Compare designs");
    await page.screenshot({ path: "/tmp/atelier-compare-mobile.png" });
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      375,
    );
    assert.deepEqual(errors, []);
    await page.close();
    console.log(offline ? "Standalone passed" : "Server passed");
  }
} finally {
  await browser.close();
}
