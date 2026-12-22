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
  page.setDefaultTimeout(45000);
  await click("Explore");
  assert.equal(await page.locator(".concepts .scene").count(), 6);
  await click("New directions ↗");
  await page.getByLabel("Creative brief").fill("Test print");
  await click("Generate directions");
  await page.getByText("Choose Launch Tower Press", { exact: true }).waitFor();
  await page
    .getByRole("button", {
      name: "Choose Launch Tower Press",
      exact: true,
      disabled: false,
    })
    .waitFor();
  await click("Choose Launch Tower Press");
  await click("Finish book");
  await click("Use this book");
  await page.locator(".activePlan").waitFor();
  const version = (await page.locator(".saveRow small").innerText())
    .split("v")
    .pop();
  const saved = await (
    await page.request.get(base + "/api/versions/" + version)
  ).json();
  assert.equal(saved.plan.concept, "Launch Tower Press");
  assert.deepEqual(
    saved.plan.spreads.slice(0, 2).map((s) => s.scene),
    saved.trial.directions[1].scenes,
  );
  assert.equal(saved.plan.attempts.length, 2);
  await page.reload({ waitUntil: "networkidle" });
  await click("Books");
  await page.getByText("Orbit · v" + version, { exact: true }).click();
  await page.locator(".activePlan").waitFor();
  await page.getByText("Manual layouts", { exact: true }).click();
  await click("Explore");
  await click("Choose Launch Tower Press");
  await click("Preview book");
  assert.equal(await page.locator(".boards .scene").count(), 3);
  await click("Close");
  await page.reload({ waitUntil: "networkidle" });
  await click("Books");
  await page.getByText("Orbit · v" + version, { exact: true }).click();
  await click("Storyboard");
  await click("Visual review");
  await click("Review book");
  await page.getByLabel("Include this edit").check();
  await click("Save new edition · 1");
  await page.locator("dialog").waitFor({ state: "hidden" });
  const v = (await page.locator(".saveRow small").innerText()).split("v").pop();
  const edited = await (
    await page.request.get(base + "/api/versions/" + v)
  ).json();
  assert.notEqual(v, version);
  assert.deepEqual(edited.plan.spreads.slice(1), saved.plan.spreads.slice(1));
  assert.equal(edited.plan.spreads[0].scene.layers[0].opacity, 0.91);
  await click("Storyboard");
  await click("Visual review");
  await page.getByText("Rethink a spread", { exact: true }).click();
  await page.getByLabel("Spread to redesign").selectOption("2");
  await click("Design alternatives");
  await page.locator(".composition").waitFor({ timeout: 90000 });
  const checkpoint = (await page.locator(".saveRow small").innerText())
    .split("v")
    .pop();
  await page.reload({ waitUntil: "networkidle" });
  await click("Books");
  await page.getByText("Orbit · v" + checkpoint, { exact: true }).click();
  await click("Night without edge");
  await click("Save new edition");
  await page.locator("dialog").waitFor({ state: "hidden" });
  const newId = (await page.locator(".saveRow small").innerText())
    .split("v")
    .pop();
  const final = await (
    await page.request.get(base + "/api/versions/" + newId)
  ).json();
  assert.deepEqual(
    final.plan.spreads.slice(0, 2),
    edited.plan.spreads.slice(0, 2),
  );
  assert.equal(final.plan.spreads[2].scene.name, "Night without edge");
  assert.equal(final.plan.spreads[2].text, edited.plan.spreads[2].text);
  await page.locator("aside textarea").fill("New story");
  await page.getByText("Manual layouts", { exact: true }).click();
  await click("Explore");
  assert.equal(await page.locator(".concepts").count(), 0);
  console.log(
    "Exploration, proof handoff, locked scenes, redesign, restore and edit passed",
  );
} finally {
  await browser.close();
}
