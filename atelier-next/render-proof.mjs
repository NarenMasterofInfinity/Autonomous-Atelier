// Render the same React scene at a fixed print scale, without any network access.
import { chromium } from "playwright";
import { readFileSync } from "node:fs";
import { basename, join } from "node:path";
const input = JSON.parse(readFileSync(0, "utf8"));
const book = process.argv.includes("--book");
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
});
try {
  const p = await browser.newPage({ viewport: { width: 1500, height: 1000 } });
  await p.route("**/*", (route) => {
    const u = new URL(route.request().url());
    if (u.origin !== "http://proof.local") return route.abort();
    const asset = book && input.assets[u.pathname];
    if (asset)
      return route.fulfill({
        body: Buffer.from(asset.body, "base64"),
        contentType: asset.mime,
      });
    if (u.pathname === "/") return route.fulfill({ path: "dist/index.html" });
    if (/^\/assets\/[\w.-]+$/.test(u.pathname))
      return route.fulfill({ path: join("dist/assets", basename(u.pathname)) });
    return route.abort();
  });
  await p.addInitScript(
    (data) => {
      if (data.book) window.atelierExport = data.book;
      else window.atelierProof = data.proof;
    },
    book ? { book: input.snapshot } : { proof: input },
  );
  await p.goto("http://proof.local/");
  await p.emulateMedia({ media: "print" });
  const scene = p.locator(".scene");
  await (book ? p.locator(".print") : scene).waitFor({ timeout: 5000 });
  await p.evaluate(async () => {
    await Promise.all([...document.images].map((im) => im.decode()));
    await document.fonts.ready;
    await new Promise((resolve) =>
      requestAnimationFrame(() => requestAnimationFrame(resolve)),
    );
  });
  if (book) {
    process.stdout.write(
      await p.pdf({ printBackground: true, preferCSSPageSize: true }),
    );
  } else {
    const metrics = await scene.evaluate((el) =>
      [...el.children].flatMap((node, index) => {
        if (node.dataset.display) return [{ display: true }];
        if (!node.dataset.kind || !node.textContent.trim()) return [];
        const range = document.createRange();
        range.selectNodeContents(node);
        const rects = [...range.getClientRects()].map((r) => [
          r.left,
          r.top,
          r.right,
          r.bottom,
        ]);
        return [
          {
            index: Number(node.dataset.layer ?? index),
            ...(node.dataset.run !== undefined
              ? { run: Number(node.dataset.run) }
              : {}),
            rects,
            size: parseFloat(getComputedStyle(node).fontSize),
            overflow:
              node.scrollHeight > node.clientHeight + 1 ||
              node.scrollWidth > node.clientWidth + 1,
          },
        ];
      }),
    );
    const jpeg = async () =>
      (await scene.screenshot({ type: "jpeg", quality: 90 })).toString(
        "base64",
      );
    const preview = await jpeg();
    await p.addStyleTag({ content: ".scene [data-kind]{visibility:hidden}" });
    process.stdout.write(
      JSON.stringify({ preview, background: await jpeg(), metrics }),
    );
  }
} finally {
  await browser.close();
}
