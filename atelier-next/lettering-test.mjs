import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 1024 } });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(6500);
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  await p.goto(new URL("examples/atelier.html", import.meta.url).href, {
    waitUntil: "networkidle",
  });
  await click("Compare designs");
  await click("Inspect Behind the launch");
  await click("Compose type");
  await click("Trace subject");
  const t = p.locator(".trace");
  const original = await t.locator("circle").count();
  assert.ok(original >= 3);
  await click("Clear outline");
  for (const [x, y] of [
    [50, 10],
    [58, 10],
    [58, 70],
    [50, 70],
  ]) {
    const b = await t.boundingBox();
    await p.mouse.click(b.x + (x * b.width) / 100, b.y + (y * b.height) / 100);
  }
  assert.equal(await t.locator("circle").count(), 4);
  await click("Undo point");
  await click("Done tracing");
  assert.equal(await p.locator(".typeCanvas clipPath").count(), 1);
  await p.getByRole("slider", { name: "Curve" }).fill("22");
  await click("Drawn caps");
  assert.equal(
    await p.locator(".typeCanvas svg[data-display] g path").count(),
    5,
  );
  await click("Drawn caps");
  await p.getByLabel("Letter fill").selectOption("photo");
  assert.equal(await p.locator(".typeCanvas pattern image").count(), 1);
  await p.setViewportSize({ width: 390, height: 844 });
  assert.equal(
    await p.locator("dialog").evaluate((el) => el.scrollWidth - el.clientWidth),
    0,
  );
  await click("Use typography");
  await click("Save version");
  await p.getByText(/^Saved · v/).waitFor();
  await p.reload({ waitUntil: "networkidle" });
  await click("Books");
  await p
    .getByText(/^Orbit · v/)
    .first()
    .click();
  await p.locator(".stage svg[data-display]").waitFor();
  assert.equal(await p.locator(".stage textPath").textContent(), "Orbit");
  assert.equal(await p.locator(".stage pattern image").count(), 1);
  assert.equal(await p.locator(".stage clipPath").count(), 1);
  assert.deepEqual(errors, []);
  console.log(
    "Subject tracing, drawn letterforms, curved image fill, mobile and offline restore passed",
  );
} finally {
  await browser.close();
}
