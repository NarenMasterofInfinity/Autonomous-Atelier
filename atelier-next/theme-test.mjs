// Replay saved live model responses in the standalone renderer. No API calls.
import { chromium } from "playwright";
import { readFileSync, mkdirSync } from "node:fs";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
const dir = ".runtime/theme-proof";
mkdirSync(dir, { recursive: true });
const cases = JSON.parse(readFileSync("examples/theme-cases.json"));
const source = new URL("../data/fixtures/photos/", import.meta.url);
function image(name) {
  if (!name) return;
  assert.match(name, /^[a-z_]+\.(png|jpg)$/);
  const type = name.endsWith(".png") ? "png" : "jpeg";
  return {
    name,
    url:
      "data:image/" +
      type +
      ";base64," +
      readFileSync(new URL(name, source)).toString("base64"),
  };
}
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
const pdfs = [];
try {
  for (const { photos, story, plan } of cases) {
    const { theme, spreads } = plan;
    const clean = (s) => s.trim().replace(/\s+/g, " ");
    assert.ok(
      plan.printReview &&
        plan.attempts.filter((a) => a.status === "ready").length === 2,
    );
    if (plan.writing === "original")
      assert.equal(clean(spreads.map((b) => b.text).join(" ")), clean(story));

    assert.equal(
      new Set([theme.heading, theme.lead, theme.reading]).size <= 2,
      true,
    );
    assert.deepEqual(
      spreads.flatMap((b) => b.photos).sort((a, b) => a - b),
      photos.map((_, i) => i),
    );
    for (const { heading, text, scene, photos: ids } of spreads) {
      const p = await browser.newPage({
        viewport: { width: 1500, height: 1000 },
      });
      const title = scene.layers.find((l) => l.kind === "title");
      for (const r of title.runs || [title])
        assert.equal(r.font, theme.heading, heading);
      const data = {
        scene,
        title: heading,
        page: {
          text,
          img: image(photos[ids[0]]),
          second: image(photos[ids[1]]),
        },
      };
      await p.addInitScript((value) => {
        window.atelierProof = value;
      }, data);
      await p.goto(new URL("examples/atelier.html", import.meta.url).href, {
        waitUntil: "networkidle",
      });
      await p.emulateMedia({ media: "print" });
      const el = p.locator(".scene");
      await el.waitFor();
      await p.evaluate(async () => {
        await document.fonts.ready;
        await Promise.all([...document.images].map((i) => i.decode()));
      });
      const body = await el.locator('[data-kind="body"]').allTextContents();

      assert.equal(clean(body.join(" ")), clean(text), heading);
      const overflow = await el
        .locator("div[data-kind]")
        .evaluateAll((nodes) =>
          nodes
            .filter(
              (n) =>
                n.scrollHeight > n.clientHeight + 1 ||
                n.scrollWidth > n.clientWidth + 1,
            )
            .map((n) => n.textContent),
        );
      assert.deepEqual(overflow, [], heading);
      const path = dir + "/" + pdfs.length + ".pdf";
      await p.pdf({ path, printBackground: true, preferCSSPageSize: true });
      pdfs.push(path);
      await p.close();
    }
    console.log(spreads[0].heading, spreads.length, theme.heading);
  }
  execFileSync("pdfunite", [...pdfs, "examples/theme-proofs.pdf"]);
} finally {
  await browser.close();
}
