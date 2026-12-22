// Measure actual visible strokes. The difference between black and white
// calibration proofs excludes counters, negative space and occluded letters.
export async function balanceInk(el, scene) {
  const text = el.locator("svg[data-index] text");
  if (!(await text.count())) return [];
  async function sample(mode) {
    await text.evaluateAll((nodes, mode) => {
      for (const node of nodes) {
        const fill = getComputedStyle(node.parentElement).fill;
        if (!fill.startsWith("rgb(")) continue;
        node.style.visibility = mode === "hidden" ? "hidden" : "";
        node.style.fill = mode === "hidden" ? "" : mode;
      }
    }, mode);
    return (await el.screenshot({ type: "png" })).toString("base64");
  }
  const paper = await sample("hidden"),
    black = await sample("black"),
    white = await sample("white");
  await text.evaluateAll((nodes) =>
    nodes.forEach((n) => n.style.removeProperty("fill")),
  );
  const colors = [
    ...new Set([
      scene.paper,
      ...scene.layers.filter((l) => l.kind === "type").map((l) => l.color),
    ]),
  ].filter((c) => /^#[a-f\d]{6}$/i.test(c));
  return el.evaluate(
    async (board, { paper, black, white, colors }) => {
      const bounds = board.getBoundingClientRect();
      const w = Math.round(bounds.width),
        h = Math.round(bounds.height);
      async function pixels(src) {
        const image = new Image();
        image.src = "data:image/png;base64," + src;
        await image.decode();
        const canvas = document.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(image, 0, 0, w, h);
        return ctx.getImageData(0, 0, w, h).data;
      }
      const [bg, lo, hi] = await Promise.all([paper, black, white].map(pixels));
      const linear = Array.from({ length: 256 }, (_, i) =>
        i <= 10 ? i / 3294.6 : ((i / 255 + 0.055) / 1.055) ** 2.4,
      );
      const light = (r, g, b) =>
        0.2126 * linear[r] + 0.7152 * linear[g] + 0.0722 * linear[b];
      const rgb = (c) =>
        c
          .slice(1)
          .match(/../g)
          .map((x) => parseInt(x, 16));
      const tint = (c, t) =>
        "#" +
        rgb(c)
          .map((v) =>
            Math.round(v * 0.19 + t * 0.81)
              .toString(16)
              .padStart(2, "0"),
          )
          .join("");
      const choices = [
        ...colors,
        ...colors.flatMap((c) => [tint(c, 0), tint(c, 255)]),
        "#111111",
        "#fafafa",
      ];
      const report = [];
      for (const svg of board.querySelectorAll("svg[data-index]")) {
        const group = svg.querySelector("g");
        const from = group?.getAttribute("fill");
        if (!/^#[a-f\d]{6}$/i.test(from)) continue;
        const threshold =
          (Number(group.getAttribute("font-size")) * 0.2 * 72) / 25.4 < 14
            ? 4.5
            : 3;
        const hist = new Float64Array(256);
        let weight = 0;
        for (const text of group.querySelectorAll("text")) {
          const box = text.getBoundingClientRect();
          for (
            let y = Math.max(0, Math.floor(box.top - bounds.top));
            y < Math.min(h, box.bottom - bounds.top);
            y++
          ) {
            for (
              let x = Math.max(0, Math.floor(box.left - bounds.left));
              x < Math.min(w, box.right - bounds.left);
              x++
            ) {
              const n = (y * w + x) * 4;
              const amount = hi[n] - lo[n];
              if (amount < 24) continue;
              hist[Math.round(light(bg[n], bg[n + 1], bg[n + 2]) * 255)] +=
                amount;
              weight += amount;
            }
          }
        }
        if (!weight) continue;
        const loss = (c) => {
          const ink = light(...rgb(c));
          let faint = 0;
          hist.forEach((v, i) => {
            if (
              (Math.max(ink, i / 255) + 0.05) /
                (Math.min(ink, i / 255) + 0.05) <
              threshold
            )
              faint += v;
          });
          return faint / weight;
        };
        const before = loss(from);
        if (before < 0.09) continue;
        let to = from,
          after = before;
        for (const candidate of choices) {
          const score = loss(candidate);
          if (score < after - 0.018) {
            to = candidate;
            after = score;
          }
        }
        if (before - after < 0.065) {
          to = from;
          after = before;
        }
        if (to !== from) group.setAttribute("fill", to);
        report.push({
          layer: Number(svg.dataset.index),
          from,
          to,
          before: Math.round(before * 100),
          after: Math.round(after * 100),
        });
      }
      return report;
    },
    { paper, black, white, colors },
  );
}
