// Render the same React scene at a fixed print scale, without any network access.
import { balanceInk } from "./ink-proof.mjs";
import { chromium } from "playwright";
import { readFileSync } from "node:fs";
import { basename, join } from "node:path";
const input = JSON.parse(readFileSync(0, "utf8"));
const gallery = process.argv.includes("--gallery");
const book = gallery || process.argv.includes("--book");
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
      if (data.book?.boards) window.atelierBoards = data.book.boards;
      else if (data.book) window.atelierExport = data.book;
      else window.atelierProof = data.proof;
    },
    book ? { book: input.snapshot } : { proof: input },
  );
  await p.goto("http://proof.local/");
  await p.emulateMedia({ media: "print" });
  const scene = p.locator(".scene");
  await (
    gallery
      ? p.locator(".artboard").first()
      : book
        ? p.locator(".print")
        : scene
  ).waitFor({ timeout: 5000 });
  await p.evaluate(async () => {
    await Promise.all([...document.images].map((im) => im.decode()));
    await Promise.all(
      [...document.querySelectorAll(".artboard svg image")].map((el) => {
        const im = new Image();
        im.src = el.getAttribute("href");
        return im.decode();
      }),
    );
    await document.fonts.ready;
    await new Promise((resolve) =>
      requestAnimationFrame(() => requestAnimationFrame(resolve)),
    );
  });
  if (gallery) {
    const images = [];
    for (const el of await p.locator(".artboard").all()) {
      const ink = process.argv.includes("--measure")
        ? await balanceInk(el, input.snapshot.boards[images.length])
        : [];
      const jpeg = (
        await el.screenshot({ type: "jpeg", quality: 86 })
      ).toString("base64");
      if (!process.argv.includes("--measure")) {
        images.push(jpeg);
        continue;
      }
      // Sample the rendered background, including tones, masks and shading.
      // This is the isolated gallery page. Never change the exported artwork.
      await el
        .locator("text")
        .evaluateAll((nodes) =>
          nodes.forEach((n) => (n.style.visibility = "hidden")),
        );
      const background = (
        await el.screenshot({ type: "jpeg", quality: 90 })
      ).toString("base64");
      await el
        .locator("text")
        .evaluateAll((nodes) =>
          nodes.forEach((n) => n.style.removeProperty("visibility")),
        );
      const notes = await el.evaluate(async (board, bg) => {
        const image = new Image();
        image.src = "data:image/jpeg;base64," + bg;
        await image.decode();
        const canvas = document.createElement("canvas");
        canvas.width = image.width;
        canvas.height = image.height;
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        ctx.drawImage(image, 0, 0);
        function light(rgb) {
          const [r, g, b] = Array.from(rgb, (v) => v / 255).map((v) =>
            v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4,
          );
          return r * 0.2126 + g * 0.7152 + b * 0.0722;
        }
        const bounds = board.getBoundingClientRect();
        const messages = new Set();
        for (const node of board.querySelectorAll("text")) {
          const rect = node.getBoundingClientRect();
          const label = "Type layer " + node.closest("svg").dataset.index;
          const pt =
            (parseFloat(getComputedStyle(node).fontSize) * 0.2 * 72) / 25.4;
          if (pt < 7) messages.add(label + " below 7 pt");
          if (
            rect.left < bounds.left - 1 ||
            rect.top < bounds.top - 1 ||
            rect.bottom > bounds.bottom + 1 ||
            rect.right > bounds.right + 1
          )
            messages.add(label + " extends outside trim");
          const fill = getComputedStyle(node).fill;
          const ink = fill.startsWith("rgb(")
            ? light(fill.match(/[0-9.]+/g))
            : null;
          let faint = 0,
            total = 0;
          const center = bounds.left + bounds.width / 2;

          // A space straddling the fold is fine. Measure individual glyphs.
          for (let i = 0; i < node.getNumberOfChars(); i++) {
            if (!node.textContent[i]?.trim()) continue;
            const box = node.getExtentOfChar(i);
            const transform = node.getScreenCTM();
            if (ink !== null) {
              const point = new DOMPoint(
                box.x + box.width / 2,
                box.y + box.height / 2,
              ).matrixTransform(transform);
              const x = point.x - bounds.left,
                y = point.y - bounds.top;
              if (x >= 0 && y >= 0 && x < bounds.width && y < bounds.height) {
                const paper = light(ctx.getImageData(x, y, 1, 1).data);
                const contrast =
                  (Math.max(ink, paper) + 0.05) / (Math.min(ink, paper) + 0.05);
                if (contrast < (pt < 14 ? 4.5 : 3)) faint++;
                total++;
              }
            }
            if (bounds.width <= bounds.height) continue;
            const x = [box.x, box.x + box.width].flatMap((a) =>
              [box.y, box.y + box.height].map(
                (b) => new DOMPoint(a, b).matrixTransform(transform).x,
              ),
            );
            if (
              Math.min(...x) < center + bounds.width * 0.012 &&
              Math.max(...x) > center - bounds.width * 0.012
            )
              messages.add(label + " close to binding");
          }
          if (total && faint / total >= 0.2)
            messages.add(label + " may lose contrast");
        }
        return [...messages];
      }, background);
      for (const r of ink) {
        if (
          r.after >= 10 &&
          !notes.includes("Type layer " + r.layer + " may lose contrast")
        )
          notes.push("Type layer " + r.layer + " may lose contrast");
      }
      images.push({ jpeg, notes, ink });
    }
    process.stdout.write(JSON.stringify(images));
  } else if (book) {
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
