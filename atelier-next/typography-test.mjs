import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 932 },
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(7000);
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  await page.goto(new URL("examples/atelier.html", import.meta.url).href, {
    waitUntil: "networkidle",
  });
  await click("Compare designs");
  await click("Inspect Field notes");
  await click("Compose type");
  await page.getByLabel("Break after").selectOption("1");
  assert.deepEqual(
    await page.locator(".typeCanvas [data-run]").allTextContents(),
    ["O", "rbit"],
  );
  await click("Join previous");
  await page.getByLabel("Break after").selectOption("2");
  await page.getByLabel("Direction", { exact: true }).selectOption("up");
  const box = await page.locator(".typeBox").boundingBox();
  await page.mouse.move(box.x + 20, box.y + 10);
  await page.mouse.down();
  await page.mouse.move(box.x + 85, box.y + 25);
  await page.mouse.up();
  assert.ok((await page.locator(".typeBox").boundingBox()).x > box.x + 50);
  await click("Body");
  await page.getByLabel("Break after").selectOption("3");
  await page.getByRole("slider", { name: "Tracking" }).fill("0.05");
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(
    await page
      .locator("dialog")
      .evaluate((el) => el.scrollWidth - el.clientWidth),
    0,
  );
  await click("Use typography");
  await click("Save version");
  await page.getByText(/^Saved · v/).waitFor();
  await page.reload({ waitUntil: "networkidle" });
  await click("Books");
  await page
    .getByText(/^Orbit · v/)
    .first()
    .click();
  await page.locator(".stage [data-run]").first().waitFor();
  const parts = await page.locator(".stage [data-run]").allTextContents();
  assert.equal(parts.slice(0, 2).join(""), "Orbit");
  assert.equal(parts.length, 4);
  assert.equal(
    parts.slice(2).join(" "),
    (await page.locator("aside textarea").inputValue()).split("\n\n")[0],
  );
  assert.deepEqual(errors, []);
  console.log(
    "Letter and phrase composition, rotation, mobile editing and save passed",
  );
} finally {
  await browser.close();
}
