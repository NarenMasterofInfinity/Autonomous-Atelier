import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  p.setDefaultTimeout(12000);
  await p.goto("http://127.0.0.1:5187/", { waitUntil: "networkidle" });
  assert.equal(
    (await p.request.get("http://127.0.0.1:5187/fixture-only")).status(),
    204,
  );
  await click("Start blank");
  await p.getByPlaceholder("Untitled").fill("Cosmos");
  await p
    .locator("input[type=file]")
    .setInputFiles(["public/sample/rocket.jpg", "public/sample/astronaut.png"]);
  await p.getByText("Photos · 2", { exact: true }).waitFor();
  await click("Design book");
  await click("Create draft");
  await p.locator(".boardCovers").waitFor({ timeout: 40000 });
  assert.equal(await p.locator(".boardCovers img").count(), 2);
  assert.equal(await p.locator(".boards img").count(), 2);
  assert.ok((await p.locator(".boardCovers textPath").count()) >= 2);
  assert.equal(
    await p
      .locator(".boards pattern image, .boardCovers pattern image")
      .count(),
    0,
  );
  assert.ok((await p.locator(".boardCovers clipPath path").count()) >= 2);
  assert.ok(
    await p
      .locator(".boards img")
      .filter({ visible: true })
      .first()
      .evaluate((el) =>
        getComputedStyle(el.parentElement).maskImage.includes("gradient"),
      ),
  );
  await p.getByText(/Generation details/).click();
  await p.getByText("Compare cover studies").click();
  assert.equal(await p.getByAltText(/Cover study/).count(), 3);
  await p.getByText(/Compared 2 alternative/).waitFor();
  await p.getByText("Print detail", { exact: true }).click();
  await p.getByText(/Photo 1 · .* ppi at largest use/).waitFor();
  await p.getByText(/Replacement · 1 contrast adjustment/).click();
  await p
    .getByText(/low-contrast strokes 100% → 0%/)
    .filter({ visible: true })
    .first()
    .waitFor();
  await p.getByText("Redesigned · Back cover", { exact: true }).waitFor();
  await click("Use this book");
  await p.locator(".activePlan").waitFor();
  const save = p.waitForEvent("download", { timeout: 35000 });
  await click("Download PDF");
  const file = await save;
  assert.equal(file.suggestedFilename(), "Cosmos.pdf");
  assert.equal(await file.failure(), null);
  await p.emulateMedia({ media: "print" });
  const widths = await p
    .locator(".print .artboard")
    .evaluateAll((nodes) =>
      nodes.map((el) => el.getBoundingClientRect().width),
    );
  assert.equal(widths.length, 4);
  assert.ok(
    widths[1] > 1.95 * widths[0] &&
      widths[2] === widths[1] &&
      widths[0] === widths[3],
  );
  console.log(
    "Default AI design, rendered critique, multi-photo spread, covers, PDF and print dimensions passed",
  );
} finally {
  await browser.close();
}
